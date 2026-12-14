' Nascosto.vbs - Putignano Utile
' Lancia un comando SENZA aprire finestre (niente finestre nere che restano aperte sul desktop).
' Lo usano le attivita' pianificate (Pianifica-Pubblica.ps1) e il controllo finale di .Pubblica.bat.
' Uso: wscript //B //Nologo Nascosto.vbs <programma> [parametri...]
'      es. wscript //B //Nologo Nascosto.vbs "C:\Dropbox\Prog\Servizi\Pubblica-Decessi.bat"
' Il comando parte nella cartella di questo file; ogni parametro viene passato tra virgolette.
If WScript.Arguments.Count = 0 Then WScript.Quit 1
Set shell = CreateObject("WScript.Shell")
shell.CurrentDirectory = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
comando = ""
For i = 0 To WScript.Arguments.Count - 1
  comando = comando & " """ & WScript.Arguments(i) & """"
Next
' 0 = finestra nascosta, False = non aspetta la fine
shell.Run "cmd /c """ & comando & " """, 0, False
