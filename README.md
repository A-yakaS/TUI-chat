# Terminal Chatting Platform

A Textual-based TUI for chatting with multiple AI models (MiniMax, DeepSeek, Claude).

## Features
- Real-time chat with streaming responses.
- Persistent chat history (saved in `~/.tui_chat/history.json`).
- Sidebar to manage multiple chat sessions.
- Multi-Model Support: Choose between MiniMax, DeepSeek, and Claude when starting a new chat.
- Delete individual chat sessions.
- Markdown rendering support.

## Setup

1.  **Set up Virtual Environment and Install Dependencies**
    ```bash
    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    ```

2.  **Configure API Keys & Models**
    Create a `.env` file in the project root with the keys for the models you want to use. You can also override the default models:
    ```
    # Required API Keys
    MINIMAX_API_KEY=your_minimax_api_key_here
    DEEPSEEK_API_KEY=your_deepseek_api_key_here
    ANTHROPIC_API_KEY=your_anthropic_api_key_here

    # Optional Custom Models
    MINIMAX_MODEL=M2.5
    DEEPSEEK_MODEL=deepseek-chat
    ANTHROPIC_MODEL=claude-3-haiku-20240307
    ```

## Usage

Run the application:
```bash
.venv/bin/python main.py
```

### Controls
- `Enter`: Send message
- `Ctrl+N`: New Chat
- `Ctrl+Q`: Quit
- `Click` on sidebar items to switch chats.