# WorkBridge — Short-Term Work & Skill Platform

A full-stack college project based on the supplied project document. It connects small businesses with students/skilled workers for short-term, project-based work and includes:
- User registration/login
- Worker and business roles
- Job/task posting
- Job browsing and filtering
- Apply to jobs
- Smart matching score
- Fair-pay estimate
- Completed-task / skill profile
- Messaging UI/API
- MongoDB persistence

The project document describes matching using skills, availability, location, task requirements, budget and duration, plus fair-pay and skill-growth/work-verification features.

## Stack
Frontend: React + Vite + React Router
Backend: Flask + Flask-CORS + PyMongo + JWT
Database: MongoDB Atlas or local MongoDB

## 1. Backend setup
```bash
cd backend
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
# source venv/bin/activate

pip install -r requirements.txt
```

Copy `.env.example` to `.env` and set:
- MONGO_URI
- JWT_SECRET
- GOOGLE_CLIENT_ID (optional; required for Google sign-in)

Run:
```bash
python app.py
```
Backend: http://localhost:5000

## 2. Frontend setup
```bash
cd frontend
npm install
npm run dev
```
Frontend: http://localhost:5173

The frontend expects the backend at:
`http://localhost:5000/api`

You can change it in `frontend/.env`.

## Demo flow
1. Register a worker account.
2. Register a business account in a second browser/incognito window.
3. Any signed-in user posts a task.
4. Any signed-in user browses jobs and applies.
5. Open a job to see matching and fair-pay information.
6. Update worker skills/profile.
7. Use Messages to demonstrate communication.

## Production deployment
Frontend can be deployed to Vercel/Netlify.
Backend can be deployed to Render/Railway.
Use MongoDB Atlas for the database. Configure these environment variables on the backend host:
- `MONGO_URI`: MongoDB Atlas connection string
- `DB_NAME`: `workbridge` (or your chosen database name)
- `JWT_SECRET`: a long, random secret unique to production

Configure `VITE_API_URL` on the frontend host to the deployed backend's API root, including `/api` (for example, `https://your-backend.example.com/api`), then redeploy the frontend. The frontend no longer falls back to localhost in production. New worker accounts receive in-app notifications when businesses post tasks, and businesses receive one when a worker applies.

Google sign-in requires a Google Cloud OAuth Web Client ID. Add the production frontend domain (`https://frontend-zeta-ruddy-68.vercel.app`) and local development origin (`http://localhost:5173`) as authorized JavaScript origins. Set that same client ID as `GOOGLE_CLIENT_ID` on the backend host and `VITE_GOOGLE_CLIENT_ID` on the frontend host, then redeploy both. Until configured, the Google button stays disabled and explains that email/password login is available.

The local `backend/.env` file must use `KEY=value` lines such as `MONGO_URI=...`; never commit it or share its connection string. If a MongoDB URI has already been exposed, rotate its database password before deployment.
