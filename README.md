Here is how to run your full MIRIX project.

You will need **two separate terminals** running at the same time: one for the Python backend and one for the Electron/React frontend.

-----

### Prerequisites

Before you start, make sure you have these installed on your system:

  * **Python** (3.8 or newer) and `pip`
  * **Node.js** (v18 or newer) and `npm`

-----

### 1\. 🚀 Run the Backend (Python)

This terminal will run your FastAPI server.

1.  **Open your first terminal** and navigate into the `backend` folder:

    ```bash
    cd path/to/your/MIRIX_Project/backend
    ```

2.  **Install Python Dependencies:**
    (You only need to do this once.)

    ```bash
    pip install -r requirements.txt
    ```

3.  **Create your `.env` file:**
    (You only need to do this once.)

      * In the `backend` folder, create a new file named `.env`.
      * Copy the content from the `.env` template, adding your real API keys:

    <!-- end list -->

    ```
    GEMINI_API_KEY="YOUR_GEMINI_API_KEY_HERE"
    GPT_API_KEY="YOUR_GPT_4_API_KEY_HERE"
    ```

4.  **Run the Server:**

    ```bash
    uvicorn app.main:app --reload
    ```

    You should see a message indicating the server is running, like `Uvicorn running on http://127.0.0.1:8000`. **Keep this terminal running.**

-----

### 2\. 🖥️ Run the Frontend (Electron)

This terminal will launch your desktop application.

1.  **Open a second, separate terminal** and navigate into the `desktop-app` folder:

    ```bash
    cd path/to/your/MIRIX_Project/desktop-app
    ```

2.  **Install Node.js Dependencies:**
    (You only need to do this once.)

    ```bash
    npm install
    ```

3.  **Run the App:**

    ```bash
    npm run dev
    ```

This command will do two things automatically:

  * Start the React development server (on port 3000).
  * Launch the Electron desktop window, which will load the React app.

Your MIRIX application should now be fully running and connected.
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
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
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
https://github.com/Krishnachaithanya987/mirix-app.git