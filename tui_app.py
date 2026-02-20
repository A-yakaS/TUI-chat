from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical, VerticalScroll
from textual.widgets import Header, Footer, Input, Button, Static, Markdown, ListItem, ListView, Label, Select
from textual.binding import Binding
from textual.reactive import reactive
from textual.worker import Worker, get_current_worker

import asyncio
from api_client import get_client
from history_manager import HistoryManager

class ChatMessage(Static):
    """A widget to display a single chat message."""
    def __init__(self, role: str, content: str, **kwargs):
        super().__init__(**kwargs)
        self.role_name = role
        self.content_text = content
        if role == "user":
            self.classes = "message-user"
            self.border_title = "You"
        else:
            self.classes = "message-assistant"
            self.border_title = "AI Assistant"

    def compose(self) -> ComposeResult:
        yield Markdown(self.content_text)
    
    def update_content(self, new_content: str):
        self.content_text = new_content
        self.query_one(Markdown).update(new_content)

class SessionListItem(ListItem):
    def __init__(self, session_id: str, title: str):
        self.session_id = session_id
        super().__init__(Label(title))

class Sidebar(Container):
    """Sidebar for chat history."""
    def compose(self) -> ComposeResult:
        yield Label("Chat History", id="history-header")
        yield ListView(id="history-list")
        yield Select(
            options=[
                ("MiniMax", "minimax"),
                ("DeepSeek", "deepseek"),
                ("Claude", "claude")
            ],
            prompt="Select AI Model",
            id="model-select",
            value="minimax"
        )
        yield Button("New Chat", id="new-chat-btn", variant="primary")

class TuiChatApp(App):
    """A Textual app for MiniMax Chat."""
    CSS = """
    Screen {
        layout: horizontal;
    }

    Sidebar {
        width: 30;
        dock: left;
        background: $panel;
        border-right: vkey $background;
        height: 100%;
    }

    #history-header {
        padding: 1;
        text-align: center;
        background: $accent;
        color: $text;
        width: 100%;
    }

    #history-list {
        height: 1fr;
    }

    #new-chat-btn {
        width: 100%;
        margin: 1 0;
    }

    #chat-container {
        width: 1fr;
        height: 100%;
        layout: vertical;
    }

    #messages-view {
        height: 1fr;
        overflow-y: auto;
        padding: 1;
    }

    #input-area {
        height: auto;
        dock: bottom;
        background: $surface;
        padding: 1;
        border-top: vkey $background;
    }

    ChatMessage {
        margin-bottom: 1;
        padding: 1;
        border: solid $secondary;
        width: 100%; 
    }

    .message-user {
        border: solid $success;
        background: $surface;
        margin-left: 10;
    }

    .message-assistant {
        border: solid $primary;
        background: $surface;
        margin-right: 10;
    }
    """

    BINDINGS = [
        Binding("ctrl+n", "new_chat", "New Chat"),
        Binding("ctrl+d", "delete_chat", "Delete Chat"),
        Binding("ctrl+q", "quit", "Quit"),
    ]

    current_session_id = reactive(None)

    def __init__(self):
        super().__init__()
        self.api_client = None
        self.history_manager = HistoryManager()

    def on_mount(self):
        self.load_history_list()
        if not self.current_session_id:
           self.action_new_chat()

    def compose(self) -> ComposeResult:
        yield Header()
        yield Sidebar()
        with Container(id="chat-container"):
            yield VerticalScroll(id="messages-view")
            with Container(id="input-area"):
                yield Input(placeholder="Type a message...", id="message-input")
        yield Footer()

    def load_history_list(self):
        history_list = self.query_one("#history-list", ListView)
        history_list.clear()
        sessions = self.history_manager.list_sessions()
        for session in sessions:
            item = SessionListItem(session['id'], session["title"])
            history_list.append(item)

    def load_session_messages(self, session_id):
        self.current_session_id = session_id
        session = self.history_manager.get_session(session_id)
        messages_view = self.query_one("#messages-view", VerticalScroll)
        messages_view.remove_children()
        
        if session:
            for msg in session["messages"]:
                messages_view.mount(ChatMessage(msg["role"], msg["content"]))
            messages_view.scroll_end()

    async def on_list_view_selected(self, event: ListView.Selected):
        if isinstance(event.item, SessionListItem):
            self.load_session_messages(event.item.session_id)

    async def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "new-chat-btn":
            self.action_new_chat()

    def action_new_chat(self):
        model_select = self.query_one("#model-select", Select)
        selected_model = model_select.value or "minimax"
        session_id = self.history_manager.create_new_session(model=selected_model)
        self.current_session_id = session_id
        self.load_history_list()
        self.load_session_messages(session_id)
        self.query_one("#message-input", Input).focus()

    def action_delete_chat(self):
        if self.current_session_id:
            self.history_manager.delete_session(self.current_session_id)
            self.current_session_id = None
            self.load_history_list()
            messages_view = self.query_one("#messages-view", VerticalScroll)
            messages_view.remove_children()
            # Optionally start a new chat if list is empty
            if not self.history_manager.list_sessions():
                self.action_new_chat()
            else:
                 # Load the first available
                 first_session = self.history_manager.list_sessions()[0]
                 self.load_session_messages(first_session["id"])

    async def on_input_submitted(self, event: Input.Submitted):
        user_input = event.value.strip()
        if not user_input:
            return

        event.input.value = ""
        
        # Display user message
        messages_view = self.query_one("#messages-view", VerticalScroll)
        messages_view.mount(ChatMessage("user", user_input))
        messages_view.scroll_end()

        # Save to history
        self.history_manager.add_message(self.current_session_id, "user", user_input)
        
        # Prepare context for API
        session = self.history_manager.get_session(self.current_session_id)
        # Convert history format to API format
        api_messages = [
            {"role": msg["role"], "content": msg["content"], "name": "User" if msg["role"] == "user" else "Assistant"}
            for msg in session["messages"]
        ]
        
        # Create assistant message placeholder
        assistant_message = ChatMessage("assistant", "...")
        messages_view.mount(assistant_message)
        messages_view.scroll_end()

        # Instantiate correct client
        try:
            api_client = get_client(session.get("model", "minimax"))
        except ValueError as e:
            assistant_message.update_content(f"Error: {str(e)}")
            return

        # Call API in background
        self.run_worker(self.stream_response(api_client, assistant_message, api_messages, session["id"]), exclusive=False)

    async def stream_response(self, api_client, message_widget: ChatMessage, messages: list, session_id: str):
        full_response = ""
        try:
            async for chunk in api_client.chat_stream(messages):
                full_response += chunk
                if self.current_session_id == session_id:
                    try:
                        message_widget.update_content(full_response)
                        self.query_one("#messages-view", VerticalScroll).scroll_end()
                    except Exception:
                        pass
            
            # Save assistant response to history
            self.history_manager.add_message(session_id, "assistant", full_response)
            
            if self.current_session_id == session_id:
                self.load_history_list()

        except Exception as e:
            if self.current_session_id == session_id:
                try:
                    message_widget.update_content(f"Error: {str(e)}")
                except Exception:
                    pass

if __name__ == "__main__":
    app = TuiChatApp()
    app.run()
