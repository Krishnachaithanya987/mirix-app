from sqlalchemy.orm import Session
from app.core.config import settings
from typing import List, AsyncGenerator
import json
import base64
import mimetypes
import os

from app.agents.tools import EpisodicMemoryTool, ImageSearchTool
from app.memory_system.episodic_memory import EpisodicMemory
from app.memory_system.resource_memory import ResourceMemory 
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langchain_openai import ChatOpenAI
from app.models.schemas import HistoryMessage 

class AgentOrchestrator:

    def __init__(self, db_session: Session):
        print("Initializing Multi-Agent Orchestrator (Vision + Tools Enabled)...")
        self.db = db_session
        
        # --- FIXED MODEL ---
        # "google/gemma-3-12b-it:free" -> Failed on Tool Use
        # "mistralai/mistral-small-3.1-24b-instruct:free" -> Supports BOTH Vision & Tools
        self.llm = ChatOpenAI(
            model="mistralai/mistral-7b-instruct:free", 
            api_key=settings.OPENROUTER_API_KEY,
            base_url="https://openrouter.ai/api/v1",
            temperature=0.1, # Lower temperature for better tool precision
            max_tokens=1024,
            default_headers={
                "HTTP-Referer": "http://localhost",
                "X-Title": "MIRIX_Project"
            }
        )
        
        self.tools = [
            EpisodicMemoryTool(db=self.db),
            ImageSearchTool(db=self.db)
        ]
        self.llm_with_tools = self.llm.bind_tools(self.tools)
        self.episodic_memory_saver = EpisodicMemory(self.db)
        self.resource_memory = ResourceMemory(self.db)
        
        print("Multi-Agent Orchestrator initialized.")

    def safe_model_validate(self, msg):
        try:
            if isinstance(msg, HistoryMessage): return msg
            if isinstance(msg, dict): return HistoryMessage.model_validate(msg)
            return None
        except Exception:
            return None

    def _encode_image(self, image_path: str) -> str:
        """Helper to encode image to base64 for the LLM."""
        try:
            with open(image_path, "rb") as image_file:
                return base64.b64encode(image_file.read()).decode('utf-8')
        except Exception as e:
            print(f"Error encoding image: {e}")
            return None

    async def astream_query(self, messages_history: List, *args) -> AsyncGenerator[str, None]:
        if not messages_history:
            yield json.dumps({"type": "token", "content": "How can I help you?"})
            return

        try:
            validated_messages = [self.safe_model_validate(msg) for msg in messages_history]
            validated_messages = [msg for msg in validated_messages if msg is not None]
        except Exception as e:
            yield json.dumps({"type": "error", "content": "Internal validation error."})
            return
        
        last_user_message = next((msg for msg in reversed(validated_messages) if msg.sender == 'user'), None)
        if not last_user_message:
            yield json.dumps({"type": "token", "content": "Please send a valid message."})
            return
        
        session_id = validated_messages[0].id
        self.episodic_memory_saver.add_chat_message(session_id, last_user_message.text)
        
        # Convert history (Handles Images & Text)
        try:
            lc_messages = self.convert_history(validated_messages)
        except Exception as e:
            print(f"Error converting history: {e}")
            yield json.dumps({"type": "error", "content": f"Error processing file: {e}"})
            return
        
        # Stream response
        final_response_text = ""
        try:
            # We use the bound model to enable tools
            async for event in self.llm_with_tools.astream_events(lc_messages, version="v2"):
                kind = event["event"]
                
                if kind == "on_chat_model_stream":
                    chunk = event["data"]["chunk"].content
                    if chunk:
                        final_response_text += chunk
                        yield json.dumps({"type": "token", "content": chunk})
                
                elif kind == "on_tool_call":
                    # Some providers return empty tool lists in stream events, safeguard against index error
                    if event["data"]["chunk"]["tool_calls"]:
                        tool_call = event["data"]["chunk"]["tool_calls"][0]
                        yield json.dumps({"type": "tool_start", "content": f"Searching {tool_call['name']}..."})

            if final_response_text:
                self.episodic_memory_saver.add_chat_message(session_id, final_response_text)

        except Exception as e:
            print(f"Error in astream_query: {e}")
            # If tool binding fails completely, fallback to non-tool model could happen here
            # But the Mistral model should handle it.
            yield json.dumps({"type": "error", "content": str(e)})

    def generate_title(self, messages_history: List[HistoryMessage]) -> str:
        return "New Chat"

    def convert_history(self, messages_history: List[HistoryMessage]) -> list:
        """
        Converts history into LangChain format.
        Supports: Text Files (RAG) AND Images (Vision).
        """
        system_prompt = "You are MIRIX, a helpful AI assistant. You can see images and read files. When analyzing images, describe them in detail."
        lc_messages = [SystemMessage(content=system_prompt)]
        
        # Find the most recent file in the history
        last_file_message = next((msg for msg in reversed(messages_history) if msg.fileId is not None), None)
        file_context_added = False

        for msg in messages_history:
            content_parts = []
            
            # 1. Handle File Attachments (Image vs Text)
            if last_file_message and msg.id == last_file_message.id and not file_context_added:
                print(f"Processing file attachment: {msg.fileName}")
                
                # Get Metadata
                metadata = self.resource_memory.get_file_metadata(msg.fileId)
                
                if metadata and os.path.exists(metadata['path']):
                    file_path = metadata['path']
                    mime_type, _ = mimetypes.guess_type(file_path)
                    
                    # --- A. IMAGE LOGIC (Vision) ---
                    if mime_type and mime_type.startswith('image'):
                        print("File is an image. Encoding for Vision Model...")
                        base64_image = self._encode_image(file_path)
                        if base64_image:
                            content_parts.append({
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:{mime_type};base64,{base64_image}"
                                }
                            })
                            content_parts.append({
                                "type": "text", 
                                "text": f"I have uploaded an image named {msg.fileName}. Please analyze it."
                            })
                    
                    # --- B. TEXT/PDF LOGIC (RAG) ---
                    else:
                        print("File is text/document. Retrieving content...")
                        file_text = self.resource_memory.get_file_content(msg.fileId) or "[Error reading file]"
                        if len(file_text) > 8000:
                            file_text = file_text[:8000] + "\n...[truncated]"
                        
                        content_parts.append({
                            "type": "text", 
                            "text": f"[FILE CONTEXT: {msg.fileName}]\n{file_text}\n\n"
                        })
                else:
                    content_parts.append({"type": "text", "text": "[System: Attached file could not be found on disk.]"})
                
                file_context_added = True

            # 2. Add User Text Prompt
            content_parts.append({"type": "text", "text": msg.text})

            # 3. Construct Message Object
            if msg.sender == 'user':
                lc_messages.append(HumanMessage(content=content_parts))
            elif msg.sender == 'ai':
                lc_messages.append(AIMessage(content=msg.text))
        
        return lc_messages