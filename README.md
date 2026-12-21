# RBI Revise

A study app for RBI Grade A/B (and SEBI, NABARD, IRDAI, PFRDA). It turns current-affairs PDFs and daily news into simple notes and exam-pattern questions, then makes you revise them until exam day.

One codebase gives you an **Android app**, an **iPhone app** (later) and a **website**.

```
backend/   FastAPI + Postgres API (Python)
app/       Expo (React Native) app: Android, iOS and web
docs/      Launch checklist for Google Play
```

## What it does

- **Sign-up and login** with your own username and password. Passwords are stored as Argon2 hashes, so nobody (not even the admin) can read them.
- **Owner/admin controls**: see every member, their activity and progress. Pause, rename, hide from the leaderboard, reset progress, delete. "Reset password" gives a one-time temporary password, and the member must change it when they next log in.
- **Add PDF**: Claude splits it into topics. Each topic gets a simple explanation, key facts, why it matters, how it can be asked, the concept behind it, a static GK link, syllabus tags, 4 MCQs (5 options) and 1 Phase 2 written question.
- **No overlaps**: a repeat is merged and sent back for revision. A newer edition of a report replaces the old one and shows "What changed". A follow-up on a scheme is linked under "The story so far".
- **Privacy of uploads**: a member's uploads stay private to them. Only the admin can share notes with everyone.
- **Tests**: daily (20 Q), weekly (40 Q) and a monthly mock (80 Q in 25 min), all with −0.25 negative marking. Answers are checked on the server and never sent to the phone before you submit.
- **Revision until the exam**: questions come back after 1, 3, 7 and 15 days, then every 30 days. A wrong answer comes back the next day. Gaps shrink as the exam gets closer.
- **Leaderboard**: today, week, month and all time. 2 points per right answer, 1 per new note read, 5 per mastered question.
- **Morning news** at 5:42 AM IST, using Claude with web search. **Hourly push**, 6:48 AM to 11:48 PM: a question on even hours, 3 quick facts on odd hours.
- **Trading-desk theme**, a ticker, a candlestick "knowledge index", a thought of the day, nerdy praise after tests, and Listen (text to speech).
- **Delete account** in the app and on a web page (`/account/delete`), which Google Play requires.

## Run it on your computer

### Backend
```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # for local testing set ENVIRONMENT=development and DATABASE_URL=sqlite:///./rbi.db
python -m app.create_admin sudharshan                # makes your owner account (asks for a password)
uvicorn app.main:app --reload
pytest -q                                            # 8 tests
```
API docs: http://localhost:8000/docs (turned off in production).

### App
```bash
cd app
npm install
cp .env.example .env        # EXPO_PUBLIC_API_URL=http://<your-PC-IP>:8000 for a phone on the same Wi-Fi
npx expo start              # press w for web, or scan the QR code with Expo Go
```

## Put it online

1. **Database**: create a free Postgres database (for example Neon or Supabase). Copy its URL into `DATABASE_URL` as `postgresql+psycopg://...`.
2. **Backend**: deploy the `backend` folder with its Dockerfile to Render, Railway or a small VPS. Set every variable from `.env.example`. `JWT_SECRET` must be a long random string. Run **one** instance only, because the scheduled jobs run inside it. Then run `python -m app.create_admin <you>` once in the host's shell.
3. **HTTPS**: use the host's HTTPS address (for example `https://api.yourdomain.com`). Put your website's address in `CORS_ORIGINS`.
4. **Website**: `cd app && npx expo export --platform web`, then upload the `dist` folder to Netlify, Vercel or Cloudflare Pages.
5. **Android**: `npm i -g eas-cli && eas login && eas init`, then `eas build -p android --profile production`. That gives an `.aab` file for Google Play. Use `--profile preview` for an `.apk` to install on your own phone.

Before building, change `com.yourname.rbirevise` in `app/app.json` to your own package name. You can't change it after the first upload.

## Costs to expect
- Google Play developer account: a one-time US$25 fee.
- Anthropic API: you pay for each PDF processed, each morning news run and each answer marked. The daily upload limit per member (`DAILY_AI_UPLOAD_LIMIT`) keeps this under control.
- Hosting and database: free tiers work to start.

See `docs/LAUNCH_CHECKLIST.md` before publishing.
