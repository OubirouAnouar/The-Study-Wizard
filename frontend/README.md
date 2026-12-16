# The Study Wizard — Frontend

React (Vite) interface for the API Gateway. It only talks to the gateway (port 8000).

## Run

```bash
cd frontend
cp .env.example .env     # optional, default is http://localhost:8000
npm install
npm run dev              # http://localhost:5173
```

Start the backend first (see the root README). Port 5173 is already in the gateway `CORS_ORIGINS`.

## Screens

| Role    | Routes                              | What it does                                  |
| ------- | ----------------------------------- | --------------------------------------------- |
| Public  | `/login`, `/register`               | Sign in, create a STUDENT account             |
| ADMIN   | `/admin`                            | Upload, retry and delete university guides    |
| STUDENT | `/student/chat`, `/student/docs`    | RAG chat with history, manage personal PDFs   |

Citations: `[n]` in an answer points to `citations[n-1]`. "Open page" fetches the PDF with the JWT and opens it at the cited page.
