Option Explicit

Dim shell, fso, scriptDir, serverPy, pyw, cmd

Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
serverPy = fso.BuildPath(scriptDir, "scripts\r6_ui_server.py")

pyw = shell.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Microsoft\WindowsApps\pythonw.exe"
If Not fso.FileExists(pyw) Then
    pyw = "pythonw.exe"
End If

If fso.FileExists(serverPy) Then
    shell.CurrentDirectory = fso.BuildPath(scriptDir, "scripts")
    cmd = Chr(34) & pyw & Chr(34) & " " & Chr(34) & serverPy & Chr(34)
    shell.Run cmd, 0, False
    WScript.Sleep 800
    shell.Run "http://127.0.0.1:8765/dashboard.html", 1, False
End If
