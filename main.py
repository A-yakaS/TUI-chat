import os
import sys
from dotenv import load_dotenv

def main():
    # Load environment variables
    load_dotenv()

    # Check for API Key
    api_key = os.getenv("MINIMAX_API_KEY")
    if not api_key:
        print("Error: MINIMAX_API_KEY not found in environment variables.")
        print("Please create a .env file with MINIMAX_API_KEY=your_key_here")
        sys.exit(1)

    # Import and run the app
    try:
        from tui_app import TuiChatApp
        app = TuiChatApp()
        app.run()
    except ImportError as e:
        print(f"Error importing application: {e}")
        print("Make sure you have installed the requirements: pip install -r requirements.txt")

if __name__ == "__main__":
    main()
