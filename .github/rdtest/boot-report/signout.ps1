# TEST ONLY. Runs as a task of the system on the throwaway test computer. Signs every user out, ends our program, lets the service manager of Windows start it, and reports.
$c = Get-Content C:\rdboot\who.json | ConvertFrom-Json; $script:note = @()
function Send-State([int]$k) {
  $n = "$($c.who)-report-$k"; $d = "C:\rdboot\$n"; New-Item -ItemType Directory -Force $d | Out-Null; $s = Get-CimInstance Win32_Service -Filter "Name='RemoteDesk'"
  @("now $((Get-Date).ToUniversalTime().ToString('HH:mm:ss')) UTC", "service $($s.State) $($s.StartMode) pid=$($s.ProcessId)", "--- notes", $script:note, "--- sessions", (query session 2>&1 | Out-String), "--- our processes",
    (Get-CimInstance Win32_Process -Filter "Name='RemoteDesk.exe'" | % { "session $($_.SessionId) $(($_.CommandLine -split ' ')[-1])" } | Out-String), "relay 21117 $((Test-NetConnection $c.relay -Port 21117 -WarningAction Ignore).TcpTestSucceeded)") | Out-File -Encoding utf8 "$d\state.txt"
  & $c.node C:\rdboot\report.js $n $d *>> C:\rdboot\upload.log
}
Send-State 0
$ids = @(query session | % { if ($_ -match '^[ >](\S*)\s+(\S+)\s+(\d+)\s+(Active|Disc)') { [int]$Matches[3] } } | ? { $_ -gt 0 })
$script:note += "sessions with a user before: $($ids -join ', ')"
foreach ($i in $ids) { logoff $i }
Start-Sleep 15
Stop-Service RemoteDesk -Force; Get-Process RemoteDesk -EA Ignore | Stop-Process -Force; Start-Sleep 3
$script:note += "our processes left before the start: $(@(Get-Process RemoteDesk -EA Ignore).Count)"
Start-Service RemoteDesk; $script:note += "started by the service manager $((Get-Date).ToUniversalTime().ToString('HH:mm:ss')) UTC"
foreach ($k in 1..6) { Start-Sleep 45; Send-State $k }
