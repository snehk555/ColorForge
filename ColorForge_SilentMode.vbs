Set WshShell = CreateObject("WScript.Shell")
' Launch ColorForge silently (0 = Hidden Window)
WshShell.Run chr(34) & "start.bat" & Chr(34), 0
Set WshShell = Nothing
