# Telegram Bot - Persian Matching Bot

## Overview
This is a Persian-language Telegram bot that facilitates user matching with questions. The bot allows users to:
- Get invite links
- Perform random matching/pairing
- Admin functionality for managing questions and users

## Project Architecture
- **Language**: Python 3.11
- **Framework**: python-telegram-bot 20.7
- **Database**: SQLite (bot.db)
- **Deployment**: Originally configured for Railway, now running on Replit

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

## Notes
- The bot uses SQLite for data persistence
- Database file (bot.db) is automatically created on first run
- All text is in Persian (Farsi)
