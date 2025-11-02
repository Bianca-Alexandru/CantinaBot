# CantinaBot Changes Summary

## What Changed

### 1. GitHub Storage for Wise Sayings ✅

**Problem:** Hosting sites charge for storage volumes  
**Solution:** Store wise sayings in a GitHub repository file

**New Features:**
- Wise sayings are automatically saved to `user_wise_sayings.txt` in your GitHub repo
- No hosting storage needed (saves money!)
- Persistent across restarts
- Automatic sync on bot startup

**How It Works:**
1. When someone uses `/add-wise-words`, the bot:
   - Adds the saying to memory
   - Immediately pushes to GitHub
   - Also saves locally as backup
2. On bot startup, it loads sayings from GitHub
3. Uses GitHub API (no git commands needed)

**Required Environment Variables:**
```
GITHUB_TOKEN=ghp_yourPersonalAccessToken
GITHUB_REPO=yourusername/yourreponame
GITHUB_FILE_PATH=user_wise_sayings.txt
```

### 2. Automatic Menu Posting Fix ✅

**Problem:** Auto-posting wasn't triggering properly  
**Solution:** Improved scheduler initialization

**Changes:**
- Scheduler now starts immediately in `on_ready()` event
- Better logging to track next scheduled time
- Fixed timezone handling for Romania time
- Proper weekday detection (skips weekends)

**How It Works:**
- Bot schedules next post for 11:30 AM Romania time (next weekday)
- If menu fetch fails, retries in 5 minutes
- If menu succeeds, schedules for next day at 11:30 AM
- Automatically skips Saturdays and Sundays

### 3. Security Improvements ✅

**Fixed:**
- Removed leaked Discord token from `.env.example`
- Added proper `.gitignore` protection
- Created `SETUP.md` with security warnings

**Action Required:**
⚠️ **REGENERATE YOUR DISCORD BOT TOKEN IMMEDIATELY** - The old token was exposed in the .env.example file!

Steps:
1. Go to https://discord.com/developers/applications
2. Select your application
3. Go to Bot section
4. Click "Reset Token"
5. Copy new token
6. Update `DISCORD_BOT_TOKEN` in your hosting panel

## Files Modified

1. **CantinaBot.py**
   - Added `import base64` for GitHub API
   - Added GitHub configuration variables
   - Added `load_github_sayings()` function
   - Added `push_github_sayings()` function
   - Modified `_persist_user_wise_storage_locked()` to push to GitHub
   - Modified `on_ready()` to load from GitHub on startup
   - Improved auto-post scheduler initialization

2. **.env.example**
   - Removed leaked token (replaced with placeholder)
   - Added GitHub configuration examples

3. **SETUP.md** (NEW)
   - Complete setup guide for fps.ms hosting
   - GitHub storage setup instructions
   - Troubleshooting section

4. **CHANGES.md** (NEW - this file)
   - Summary of all changes

## Setup Instructions

See `SETUP.md` for complete setup guide.

**Quick Start:**
1. Upload `CantinaBot.py`, `requirements.txt`, `Procfile` to server
2. Set environment variables in hosting panel
3. (Optional) Set up GitHub storage for wise sayings
4. Start the bot

## Testing Checklist

After deploying, verify:

- [ ] Bot connects and shows "✅ Logged in as..." in logs
- [ ] `/meniu` command works and posts menu
- [ ] Auto-post scheduler shows "🕒 Auto menu timer initialised" in logs
- [ ] `/add-wise-words` saves to GitHub (check your repo file)
- [ ] `/wise-words` shows the added saying
- [ ] Bot survives restart (wise sayings still there)

## Memory Usage Note

If you're still getting "Killed" errors (exit code 137):

**Option 1: Increase RAM (recommended)**
- Upgrade hosting plan
- PyMuPDF needs ~100-200MB during install

**Option 2: Remove PyMuPDF** (disables menu feature)
- Edit `requirements.txt`
- Remove line: `PyMuPDF<1.25.0,>=1.24.0`
- Bot will still work for wise words and other features

**Option 3: Pre-install dependencies**
- Ask hosting support if they can pre-install packages in the image
- Or use a custom Docker image

## Support

If you run into issues:
1. Check the console logs in your hosting panel
2. Look for error messages starting with ❌
3. Verify all environment variables are set correctly
4. Make sure GitHub token has `repo` permission

Enjoy your upgraded CantinaBot! 🎉
