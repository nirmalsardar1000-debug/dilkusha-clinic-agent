# Dilkusha Clinic Appointment Assistant (Python)

## Technology
- Python 3.11+
- FastAPI
- SQLite
- HTML/CSS/JavaScript frontend

This is a guided appointment-booking assistant. It does not use a generative AI/LLM yet; it uses a predictable conversation flow to collect and validate booking details. An LLM can be added later for more natural language understanding.

## 1. Run locally in VS Code

1. Install Python 3.11 or newer from https://www.python.org/downloads/
   - On Windows, tick **Add Python to PATH** during installation.
2. Install VS Code and open this project folder.
3. Open Terminal > New Terminal.
4. Create a virtual environment:

   Windows:
   ```powershell
   py -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks activation, use Command Prompt terminal:
   ```bat
   .venv\Scripts\activate.bat
   ```

   macOS/Linux:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

5. Install dependencies:
   ```bash
   python -m pip install -r requirements.txt
   ```
6. Start the server:
   ```bash
   uvicorn app:app --reload
   ```
7. Open http://127.0.0.1:8000 in your browser.
8. API documentation: http://127.0.0.1:8000/docs

## 2. Test a booking

Use a future date (at least tomorrow). Enter:
- Patient name
- 10-digit Indian mobile number
- General Medicine / ENT Specialist / Child Specialist
- Date in DD-MM-YYYY
- Time in 24-hour format, e.g. 10:30
- Type YES to confirm

The database file `clinic_appointments.db` is created automatically in the project folder.

## 3. View appointments (admin)

Set a strong admin key before running/deploying:
- Windows PowerShell: `$env:ADMIN_KEY="your-long-random-secret"`
- macOS/Linux: `export ADMIN_KEY="your-long-random-secret"`

Then visit `http://127.0.0.1:8000/docs`, use GET `/api/admin/appointments`, and add header:
`x-admin-key: your-long-random-secret`

CSV export: GET `/api/admin/appointments.csv` with the same header.

Do not share the admin key with patients.

## 4. Go live using Render

This project includes `render.yaml`.
1. Create a GitHub account if you do not have one.
2. Create a new GitHub repository and upload the project files (not the `.venv` folder or database).
3. Sign in at https://render.com and connect GitHub.
4. Choose **New > Blueprint** and select this repository.
5. Render reads `render.yaml`; review the service and deploy.
6. In Render Environment settings, set `ADMIN_KEY` to a long random secret.
7. The app uses a persistent disk mounted at `/var/data`, so set `DATABASE_PATH=/var/data/clinic_appointments.db` (the blueprint includes this).
8. After deployment, open the Render URL and test a complete appointment.

Important: the included Render blueprint is configured for a persistent disk. Check current Render pricing and disk availability before deploying. A free ephemeral service may lose SQLite data after restart/redeploy.

## 5. Put it on your existing clinic website

The simplest option is to link a button on your website to the Render URL. To embed it in a page, use:
```html
<iframe src="https://YOUR-RENDER-URL.onrender.com" title="Clinic Appointment Assistant"
        style="width:100%;max-width:560px;height:700px;border:0;border-radius:18px"></iframe>
```

## Important clinic setup before public launch
- Confirm actual doctor schedules, clinic opening hours, fees, and appointment slot durations.
- This starter does not send SMS, WhatsApp, or email notifications.
- It does not verify doctor availability in real time. It stores the request and tells the patient clinic staff will confirm by phone.
- Serial numbers are generated per appointment date. If you later need doctor-wise serials, queue management, cancellations, or staff dashboard, add those features before launch.
- The conversation session is held in server memory; if the server restarts, an unfinished chat must start again. Confirmed appointments remain in SQLite on the persistent disk.
- Use HTTPS (Render provides it), strong admin key, backups, access controls, and a privacy notice before collecting real patient data. Avoid collecting medical details in this starter.
