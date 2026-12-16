# Nome: Pianifica-Pubblica.ps1
# Descrizione: crea (o aggiorna) le attivita' pianificate di Windows di Putignano Utile:
#   - "Putignano Utile - Pubblica": lancia .Pubblica.bat ogni giorno alle 08:20
#   - "Putignano Utile - Decessi":  lancia Pubblica-Decessi.bat ogni 2 ore, dalle 07:10 alle 21:10
#     (ricontrolla l'elenco dei decessi e pubblica il solo decessi.json)
#   - "Putignano Utile - Palestra": lancia Pubblica-Palestra.bat ogni ora (alle :35)
#   - "Putignano Utile - Albo":     lancia Pubblica-Albo.bat 3 volte al giorno (07:40, 12:40, 18:40)
#     (legge l'Albo pretorio del Comune e pubblica il solo albo.json: servizio Avvisi del Comune)
#     (se l'orario settimanale della palestra e' cambiato ricostruisce tutti i dati e li pubblica)
#   Se a quell'ora il PC e' spento, partono appena viene acceso.
#   Partono senza aprire finestre (tramite Nascosto.vbs); l'esito si legge nei rispettivi file -log.txt.
# Uso: viene richiamato da .Pubblica.bat a ogni pubblicazione (cosi' gli orari cambiati qui entrano subito in vigore);
#      si puo' anche lanciare a mano con
#      powershell -NoProfile -ExecutionPolicy Bypass -File Pianifica-Pubblica.ps1

function Pianifica($Nome, $File, $Orari, $Descrizione) {
    $Bat = Join-Path $PSScriptRoot $File
    # senza finestre: Nascosto.vbs lancia il .bat nascosto (con Windows Terminal "/min" non basta e le finestre restavano aperte)
    $Vbs = Join-Path $PSScriptRoot "Nascosto.vbs"
    $azione = New-ScheduledTaskAction -Execute "wscript.exe" -Argument "//B //Nologo `"$Vbs`" `"$Bat`"" -WorkingDirectory $PSScriptRoot
    $quando = @($Orari | ForEach-Object { New-ScheduledTaskTrigger -Daily -At $_ })
    $regole = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
    Register-ScheduledTask -TaskName $Nome -Action $azione -Trigger $quando -Settings $regole -Description $Descrizione -Force | Out-Null
    $t = Get-ScheduledTask -TaskName $Nome -ErrorAction SilentlyContinue
    if ($t) { Write-Output "Attivita' pianificata '$Nome' attiva: ogni giorno alle $($Orari -join ', ')" } else { Write-Output "ATTIVITA' PIANIFICATA '$Nome' NON CREATA" }
}

Pianifica "Putignano Utile - Pubblica" ".Pubblica.bat" @("08:20") `
    "Aggiorna i dati di Putignano Utile (carburanti, farmacie, palestra, allerte, notizie) e li pubblica su GitHub"

Pianifica "Putignano Utile - Decessi" "Pubblica-Decessi.bat" @("07:10", "09:10", "11:10", "13:10", "15:10", "17:10", "19:10", "21:10") `
    "Ricontrolla i decessi a Putignano (Funer24 e pagine Facebook delle agenzie) e pubblica decessi.json su GitHub"

Pianifica "Putignano Utile - Palestra" "Pubblica-Palestra.bat" @(0..23 | ForEach-Object { "{0:D2}:35" -f $_ }) `
    "Ogni ora controlla se l'orario settimanale della palestra Joy Fit e' cambiato; se si', ricostruisce i dati e li pubblica su GitHub"

Pianifica "Putignano Utile - Albo" "Pubblica-Albo.bat" @("07:40", "12:40", "18:40") `
    "Legge l'Albo pretorio del Comune di Putignano (ordinanze, avvisi, bandi) e pubblica albo.json su GitHub"
