# Buzzerly · Live quiz

**Ek game mein maximum 200 players aur 1 host.** Lobby mein live count dikhega. 200 seats bharne par naye player ko Room full message milega. Purane player apna saved connection resume kar sakte hain. Lobby se kisi ko remove karne par ek seat free ho jayegi.

## Windows par kaise chalayein

1. ZIP par right-click karke **Extract All** karein. Folder ko kisi short, writable location par rakhein, jaise `C:\Buzzerly`.
2. Laptop par **Python 3.12 (64-bit)** hona chahiye. Agar installed nahi hai, [Python for Windows](https://www.python.org/downloads/windows/) se Python 3.12 ka x64 installer use karein. Setup mein **Add Python to PATH** select karein.
3. **Start.bat** double-click karein. **1** se sirf laptop par practice hogi. **2** se same private Wi-Fi ya hotspot par phones join kar sakte hain.
4. First run par browser mein Host Studio aur Notepad mein password khulega. Username **admin** hai. Password project ke `data/initial-password` mein bhi milta hai. Projector share karne se pehle Notepad band karein.
5. **Code Storm · C Fundamentals** ke 10 questions ready hain. **Start Hosting** dabayein. Apna quiz banane ke liye **New quiz** choose karein.

Python 3.12 x64 ke liye Windows packages aur built website ZIP mein included hain. App chalane ke liye Docker, Redis, Node.js ya database setup ki zaroorat nahi hai. Baaki supported Python versions par first run ke liye internet lag sakta hai.

### Students kaise join karein

- Phone aur laptop ko ek hi trusted network par connect karein. Start menu mein **2** choose karein. Agar multiple addresses dikhein, Windows `ipconfig` mein Wi-Fi ka IPv4 address match karein.
- Windows Firewall prompt aaye to sirf **Private networks** allow karein. Phone ke camera se QR scan karein. Manual join ke liye terminal mein diya **Player link** open karke PIN enter karein.
- Name aur avatar choose karein. Question projector par dikhega. Phone par matching shape tap karein. Ek tap ke baad answer lock ho jaata hai.
- **Start** se new entries close ho jaati hain. Existing player apne original browser aur play URL mein refresh kar sakta hai.

### Host controls

- Quiz autosave ke liye title, question, 2–4 options aur kam se kam ek correct answer dein. **Saved ✓** dikhne tak wait karein. Ek se zyada options correct hain to unmein se koi bhi ek select karne par marks milenge.
- Lobby mein speaker se music on karein. Player par click karke remove kar sakte hain. **Lock lobby** se new entries rok sakte hain.
- Har round ke baad **Leaderboard**, phir **Next question** select karein. Final round ke baad **Show podium → View report → Export CSV**.
- App chalne tak terminal open rakhein. Close karne ke liye **Ctrl+C** press karein. Dobara chalane ke liye wahi **Start.bat** use karein.

### Agar problem aaye

| Problem | Kya karein |
|---|---|
| Python missing | Python 3.12 x64 aur pip install karein. Phir Start.bat reopen karein. |
| Browser nahi khula | Terminal ka Host Studio URL open karein. Local mode mein [Host Studio](http://127.0.0.1:8080/studio) use karein. |
| Phone connect nahi ho raha | Mode 2 use karein. Phone par localhost wala link kaam nahi karega. School Wi-Fi devices ko isolate kar sakta hai. Private hotspot try karein. |
| Port 8080 busy | Pehle se chal rahi Buzzerly window band karein. |
| Setup incomplete | App close karke sirf `app/.venv` remove karein aur launcher dobara chalayein. `data` folder preserve karein. |
| Password kho gaya | First password ko `data/initial-password` mein Notepad se dekhein. Password change kiya tha to docs mein reset steps dekhein. |

### Backup

App stop karne ke baad poora **data** folder private jagah copy karein. Isi mein SQLite database, images, results aur keys hain. Kisi aur ke saath apni working copy share karte waqt data folder include na karein. Original ZIP share kar sakte hain.

Ye single-laptop edition hai. Local Wi-Fi mode HTTP use karta hai. Trusted private network par chalayein. Internet par port forward na karein. Event se pehle actual phones aur projector ke saath rehearsal karein.

[Developer setup and tests](docs/development.md) · [Architecture](docs/architecture.md) · [QA results](docs/QA.md)
