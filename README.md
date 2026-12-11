# Pediatric Patient Tracking System

A desktop application for managing a children's clinic, built on top of a relational **Microsoft SQL Server** database. Developed as a course project for a SQL / database course.

The app lets clinic staff log in and manage doctors, guardians (parents), pediatric patients, doctor–patient assignments, and medical examinations through a graphical interface. The user interface is in Turkish.

## Features

- **Secure login:** passwords are stored as salted **bcrypt** hashes, never in plain text.
- **Dashboard:** record counts for every table and the 10 most recent examinations (multi-table `JOIN`).
- **Full CRUD** (create, read, update, delete) for five modules: doctors, guardians, patients, assignments, examinations.
- **Examination detail view** combining patient, doctor, complaint, diagnosis, treatment and follow-up date.
- **Referential integrity:** foreign keys prevent orphaned records; deleting a record that is still referenced shows a clear error message instead of corrupting data.
- **Parameterized queries** for all user input, which protects against SQL injection.
- **Automatic setup:** on first launch the app creates the database, all tables and a small set of sample data.

## Database schema

Six tables:

| Table | Purpose | Key relationships |
|---|---|---|
| `users` | Application logins (hashed passwords, role, active flag) | — |
| `doctors` | Doctors, specialty, title, status | — |
| `guardians` | Parents / guardians, contact and emergency contact | — |
| `patients` | Children: birth date, blood type, allergies, chronic conditions | `guardian_id` → `guardians.id` |
| `assignments` | Which doctor follows which patient | `doctor_id` → `doctors.id`, `patient_id` → `patients.id` |
| `examinations` | Visits: complaint, diagnosis, treatment, control date, status | `patient_id` → `patients.id`, `doctor_id` → `doctors.id` |

A guardian can have several children, and a patient can have several doctors and several examinations (one-to-many and many-to-many through `assignments`).

## Sample data

The first launch loads **entirely fictional** sample data: 15 doctors, 15 guardians, 20 patients, 15 assignments and 15 examinations. Names, ID numbers, phone numbers, e-mail addresses and medical records are made up for demonstration. **No real patient data is included, and none should ever be committed to this repository.**

## Requirements

- Windows (the connection uses Windows authentication via `Trusted_Connection`)
- Python 3.9+ (with Tkinter, included in the standard Windows installer)
- Microsoft SQL Server (Express edition is enough), running on `localhost`
- [ODBC Driver 17 for SQL Server](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server)

```bash
pip install pyodbc bcrypt
```

If your server is not on `localhost`, change the `SERVER` variable at the top of the script.

## How to run

```bash
python pediatric_patient_tracking.py
```

The app creates the `PediatricPatientTracking` database automatically if it does not exist.

### Demo login

On first run a demo administrator account (`admin`) is created. **This account is for demonstration only; change the password before using the system for anything real.**

## Project structure

```
pediatric_patient_tracking.py   # database setup, sample data, login window and main application
```

## Possible improvements

- Search and filtering in the list views
- Role-based permissions (the `role` column exists but all users currently have the same access)
- Move the database settings and the default credentials out of the source code (environment variables)
- Export the schema and queries as separate `.sql` scripts
