# Sumit AI — Personal AI Platform

A Flask + SQLite web application with user registration/login, private chat history and an AI chat endpoint.

## Requirements
- Python 3.10 or newer
- Internet connection for installing packages and real AI responses
- An API key for real AI responses (optional for demo mode)

## Run in VS Code (Windows)
1. Extract/open the `Sumit_AI` folder in VS Code.
2. Open Terminal → New Terminal.
3. Create virtual environment:
   `py -m venv .venv`
4. Activate it:
   PowerShell: `.\.venv\Scripts\Activate.ps1`
   If PowerShell blocks activation, use Command Prompt:
   `.\.venv\Scripts\activate.bat`
5. Install packages:
   `python -m pip install -r requirements.txt`
6. Copy `.env.example` to `.env`.
   In Windows PowerShell: `Copy-Item .env.example .env`
7. Open `.env` and paste your API key after `OPENAI_API_KEY=` to enable real AI. Leave it blank to use demo mode.
8. Start:
   `python app.py`
9. Open `http://127.0.0.1:5000` in Chrome and register an account.

## Features
- Secure password hashing
- User-specific chat history stored in SQLite
- New chats and chat deletion
- Responsive interface
- Demo mode when no API key is configured

## Important before deployment
This is a learning/college project starter, not a production-hardened service. Change `SECRET_KEY`, disable Flask debug mode, use HTTPS, add CSRF protection and rate limiting, configure secure cookies, and use a production WSGI server before public deployment. Never share or commit `.env` or your API key.
