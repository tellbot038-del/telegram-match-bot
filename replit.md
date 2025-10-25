# Telegram Bot - Persian Matching Bot

## Overview
This is a Persian-language Telegram bot that facilitates user matching with questions. The bot allows users to:
- Get invite links
- Perform random matching/pairing
- Admin functionality for managing questions and users

## Project Architecture
- **Language**: Python 3.11
- **Framework**: python-telegram-bot 20.7
- **Web Server**: Flask (for Keep-Alive on port 5000)
- **Database**: SQLite (bot.db)
- **Deployment**: Originally configured for Railway, now running on Replit
- **Keep-Alive**: Flask server on port 5000 for uptime monitoring

## Current State
This project was imported from GitHub and configured to run in the Replit environment on **October 24, 2025**.

### Database Schema
- `users`: Stores user information (user_id, username, first_name, chat_id)
- `questions`: Stores questions and options for matching
- `matches`: Tracks user pairings and current question progress
- `answers`: Records user answers to questions

## Environment Variables
Required environment variables:
- `TOKEN`: Telegram bot token (required for bot operation)
- `ADMIN_ID`: Telegram user ID for admin access (optional, defaults to 458427250)

**IMPORTANT**: The bot will not function without a valid Telegram bot token set in the `TOKEN` environment variable.

## Recent Changes
- **2025-10-25**: Added Keep-Alive functionality
  - Installed Flask for Keep-Alive server
  - Created keep_alive.py with Flask server on port 5000
  - Integrated keep_alive() into bot.py before polling starts
  - Keep-Alive server provides two endpoints: `/` and `/health`
  - Bot and Keep-Alive server run simultaneously in single workflow
  - Changed from port 8080 to port 5000 for external accessibility
  - Ready for UptimeRobot monitoring with public URL

- **2025-10-24**: Initial import and Replit environment setup
  - Installed Python 3.11
  - Installed python-telegram-bot dependencies
  - Created workflow for bot execution
  - Added .gitignore for Python projects
  - Created documentation
  - Fixed security issue: removed hardcoded token from source code
  - Added token validation with `.strip()` to handle whitespace
  - Bot is now running successfully and polling for updates

## Admin Commands
When logged in as admin (based on ADMIN_ID):
- `/admin` - Show admin panel
- `/add_question` - Add new question (format: `/add_question question?option1|option2|option3|option4`)
- `/list_users` - List all registered users
- `/msg_to_user ID TEXT` - Send message to specific user

## User Commands
- `/start` - Start the bot and get main menu

## Keep-Alive Server
The bot includes a Flask-based Keep-Alive server running on port 5000:
- **Endpoint `/`**: Returns "Bot is alive!" message
- **Endpoint `/health`**: Returns JSON health status `{"status": "ok", "message": "Telegram bot is running"}`
- Server runs in a daemon thread alongside the Telegram bot
- Compatible with UptimeRobot for 24/7 monitoring
- **Public URL**: Use your Replit dev domain (check REPLIT_DEV_DOMAIN environment variable)

### Setting up UptimeRobot:
1. Go to [UptimeRobot.com](https://uptimerobot.com) and create an account
2. Click "Add New Monitor"
3. Monitor Type: HTTP(s)
4. Friendly Name: "Telegram Matching Bot"
5. URL: Use your public Replit URL (e.g., `https://your-repl.username.repl.dev/`)
6. Monitoring Interval: 5 minutes
7. Click "Create Monitor"

## Notes
- The bot uses SQLite for data persistence
- Database file (bot.db) is automatically created on first run
- All text is in Persian (Farsi)
- Port 5000 is used for Keep-Alive (the only externally accessible port in Replit)
