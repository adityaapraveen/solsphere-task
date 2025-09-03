
# Solsphere Technical Assignment

## Run Locally

Clone the project

```bash
  git clone "https://github.com/adityaapraveen/solsphere-task"
```

Go to the project directory

```bash
  cd solsphere-task
```

Install dependencies

```bash
  pip install -r sys-utility/requirements.txt

```

Start the utility

```bash
  cd sys-utility
  python utility_script.py 
```

Open another terminal to start the backend

```bash
  cd backend
  python app.py
```

open another terminal to view the frontend 

```bash
  cd frontend
  npm install
  npm run dev
```

->To convert the Python script to executables

```bash
  pip install pyinstaller
```
a} To covert it to .exe

```bash
  pyinstaller --onefile --windowed utility_script.py

```
b} To covert it to ELF

```bash
  pyinstaller --onefile utility_script.py

```
c} To convert it to .app
```bash
pyinstaller --onefile --windowed --name "MyApp" your_script.py
```