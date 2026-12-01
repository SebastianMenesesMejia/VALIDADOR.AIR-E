Set fso = CreateObject("Scripting.FileSystemObject")
launcherPath = fso.BuildPath(fso.GetParentFolderName(WScript.ScriptFullName), "CREG_Validator.bat")

If Not fso.FileExists(launcherPath) Then
    MsgBox "No se encontró el archivo de inicio:" & vbCrLf & launcherPath, vbCritical, "Validador CREG"
    WScript.Quit 1
End If

exitCode = CreateObject("Wscript.Shell").Run("""" & launcherPath & """", 0, True)
If exitCode <> 0 Then
    MsgBox "No se pudo iniciar el Validador CREG (código " & exitCode & ")." & vbCrLf & _
        "Ejecuta CREG_Validator.bat desde la carpeta del proyecto para ver el error.", _
        vbCritical, "Validador CREG"
End If
