# Nome: Pianifica-Pubblica.ps1
# Descrizione: crea (o aggiorna) l'attivita' pianificata di Windows che lancia Pubblica.bat
#              ogni giorno alle 08:20. Se a quell'ora il PC e' spento, parte appena viene acceso.
# Uso: viene richiamato da Pubblica.bat; si puo' anche lanciare a mano con
#      powershell -NoProfile -ExecutionPolicy Bypass -File Pianifica-Pubblica.ps1

$Nome = "Putignano Utile - Pubblica"
$Bat = Join-Path $PSScriptRoot "Pubblica.bat"

$azione = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c start `"`" /min `"$Bat`"" -WorkingDirectory $PSScriptRoot
$quando = New-ScheduledTaskTrigger -Daily -At "08:20"
$regole = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 30)

Register-ScheduledTask -TaskName $Nome -Action $azione -Trigger $quando -Settings $regole `
    -Description "Aggiorna i dati di Putignano Utile (carburanti, farmacie, palestra, allerte, notizie) e li pubblica su GitHub" -Force | Out-Null

$t = Get-ScheduledTask -TaskName $Nome -ErrorAction SilentlyContinue
if ($t) { Write-Output "Attivita' pianificata '$Nome' attiva: ogni giorno alle 08:20" } else { Write-Output "ATTIVITA' PIANIFICATA NON CREATA" }
