Set UAC = CreateObject("Shell.Application")
UAC.ShellExecute "python", "main.py", "", "runas", 1
