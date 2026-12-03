@echo off
title Poker Room - Local Practice
echo Starting Poker Room in WSL Ubuntu...
echo Open http://localhost:8765 in your browser.
echo Keep this window open while playing. Press Ctrl+C to stop.
wsl.exe -d Ubuntu --cd /home/porigon/projects/poker2 python3 server.py
pause
