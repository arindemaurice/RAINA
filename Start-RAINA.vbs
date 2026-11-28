' RAINA Always-On Windowless Desktop Robot Launcher (Copyright (c) 2026 Arinde Maurice)
' Note: Flag 1 (SW_SHOWNORMAL) ensures Windows displays RAINA visibly on desktop with zero console!
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh  = CreateObject("WScript.Shell")
rootDir = fso.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = rootDir
If fso.FileExists(rootDir & "\RAINA.exe") Then
    sh.Run """" & rootDir & "\RAINA.exe""", 1, False
ElseIf fso.FileExists(rootDir & "\dist\RAINA\RAINA.exe") Then
    sh.CurrentDirectory = rootDir & "\dist\RAINA"
    sh.Run """" & rootDir & "\dist\RAINA\RAINA.exe""", 1, False
Else
    sh.Run "pythonw.exe """ & rootDir & "\apps\desktop_companion\main.py""", 1, False
End If
