# CivicLedger - Beginner-friendly Python blockchain prototype

## Requirements
- Python 3.9 or newer
- Internet connection for the first-time Streamlit installation

## Run on Windows
1. Extract the ZIP file.
2. Open Command Prompt in the extracted folder.
3. Install the required package:
   `python -m pip install -r requirements.txt`
4. Start the application:
   `python -m streamlit run app.py`
5. A browser tab will open with CivicLedger.

## Demonstration sequence
1. Choose **Citizen** and file a complaint.
2. Choose **Municipal Department** and assign it to a contractor.
3. Choose **Contractor** and mark the complaint as fixed.
4. Choose **Citizen** and confirm or reject the work.
5. Choose **Supervisor / Auditor** to review the history.
6. Open Blockchain verification to show that the chain is valid.

## How the blockchain part works
- Each important complaint action becomes a block.
- SHA-256 creates a hash for each block.
- Each block stores the previous block's hash.
- The verification function recalculates hashes and checks links.
- If saved block data is edited without recalculating the chain, verification fails.

## Important limitations
This is a teaching prototype, not a production blockchain:
- It runs on one computer and uses a local JSON file.
- The role selector is for demonstration, not secure authentication.
- It does not use mining, a peer-to-peer network, or real digital signatures.
- It does not prove that physical repair work really happened.
- Photo evidence is represented only by an optional text note in this simple version. A future version could store a photo's SHA-256 hash rather than storing the photo itself.
