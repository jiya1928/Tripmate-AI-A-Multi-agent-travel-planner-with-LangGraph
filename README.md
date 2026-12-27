# Tripmate-AI-A-Multi-agent-travel-planner-with-LangGraph


A multi-agent travel planner built with **LangGraph**, **FastAPI**, and vanilla **HTML, CSS, and JavaScript**.

Type a trip in plain English, like "Plan a 3 day trip from Delhi to Kathmandu for 2 people with budget 50000", and a team of AI agents searches flights, finds hotels, builds a day-wise itinerary, and combines everything into one final travel plan that you can also download as a PDF.

## Features

- Multi-agent workflow powered by LangGraph
- Separate agents for flights, hotels, itinerary, and the final answer
- Natural language trip requests, no forms to fill
- Conversation memory using thread IDs, so follow-up questions keep context
- Markdown rendering of the final plan, including tables
- One-click PDF download of your travel plan
- Clean, responsive web interface

## How It Works

1. The user types a travel request in the web page.
2. The frontend sends it to the FastAPI backend at `/api/travel`.
3. LangGraph runs the agent workflow: flight agent, hotel agent, itinerary agent, and final agent.
4. The combined answer is returned and displayed on the page.
5. The user can download the plan as a PDF.

## Tech Stack

- **Python**
- **LangGraph** for the multi-agent workflow
- **LangChain** for LLM and tool integration
- **FastAPI** for the backend API
- **Uvicorn** as the ASGI server
- **Jinja2** for serving the HTML page
- **HTML, CSS, JavaScript** for the frontend
- **Marked.js** for Markdown rendering
- **html2pdf.js** for PDF download

## Project Structure

```text
Tripmate-AI/
├── app.py
├── backend.py
├── requirements.txt
├── README.md
├── .env
├── templates/
│   └── index.html
└── static/
    ├── style.css
    └── script.js
```

## Setup

### 1. Clone the repository

```bash
git clone <your-repository-url>
cd Tripmate-AI
```

### 2. Create and activate a virtual environment

Windows:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

macOS / Linux:

```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Add your API keys

Create a `.env` file in the project root:

```env
GROQ_API_KEY=your_groq_api_key_here
TAVILY_API_KEY=your_tavily_api_key_here
```

Never commit your `.env` file to GitHub.

### 5. Run the app

```bash
uvicorn app:app --reload
```

or

```bash
python app.py
```

Then open this in your browser:

```text
http://127.0.0.1:8000
```

## API

### `GET /`

Serves the web page.

### `POST /api/travel`

Request body:

```json
{
  "message": "Plan a 3 day trip from Delhi to Kathmandu for 2 people with budget 50000",
  "thread_id": null
}
```

Response:

```json
{
  "success": true,
  "thread_id": "your-thread-id",
  "answer": "Your complete travel plan in Markdown",
  "flight_results": "...",
  "hotel_results": "...",
  "itinerary": "...",
  "llm_calls": 4
}
```

Send the same `thread_id` in the next request to continue the same conversation.

## Example Prompts

- Plan a 2 day trip from London to Paris
- Plan a 3 day trip from Delhi to Kathmandu for 2 people with budget 50000
- Plan a 5 day trip from Mumbai to Goa
- Plan a trip from Canada to India

## Notes

- Flight and hotel results come from live search tools, so prices and availability can change.
- Always confirm bookings on the official airline or hotel website before paying.
- The first request can take some time because multiple agents run one after another.

## License

This project is for learning purposes.