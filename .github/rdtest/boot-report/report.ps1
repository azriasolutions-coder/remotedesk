# TEST ONLY. Runs as a startup task on the throwaway test computer: what is the state after the boot?
$c = Get-Content C:\rdboot\who.json | ConvertFrom-Json; $boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
$after = Test-Path C:\rdboot\restarting; $waits = if ($after) { 15, 60, 180, 300 } else { , 0 }; $k = 0
foreach ($w in $waits) {
  Start-Sleep $w; $k++; $n = "boot-$($c.who)-" + $(if ($after) { "after$k" } else { "before" }); $d = "C:\rdboot\$n"; New-Item -ItemType Directory -Force $d | Out-Null
  $s = Get-CimInstance Win32_Service -Filter "Name='$($c.name)'"
  @("now $(Get-Date -Format o)", "boot $($boot.ToString('o'))", "seconds since boot $([int]((Get-Date) - $boot).TotalSeconds)",
    "service $($s.State) $($s.StartMode) delayed=$($s.DelayedAutoStart) exit=$($s.ExitCode) pid=$($s.ProcessId)", "--- sessions", (query session 2>&1 | Out-String), "--- processes",
    (Get-CimInstance Win32_Process -Filter "Name='$($c.name).exe'" | % { "session $($_.SessionId) started $($_.CreationDate.ToString('o')) $($_.CommandLine)" } | Out-String),
    "--- network", (Get-NetAdapter -EA Ignore | % { "$($_.Name) $($_.Status) $($_.LinkSpeed)" } | Out-String), (Get-NetIPAddress -AddressFamily IPv4 -EA Ignore | % { "$($_.InterfaceAlias) $($_.IPAddress)" } | Out-String),
    "relay name $((Resolve-DnsName $c.relay -Type A -EA Ignore).IPAddress)", "relay 21116 $((Test-NetConnection $c.relay -Port 21116 -WarningAction Ignore).TcpTestSucceeded)", "relay 21117 $((Test-NetConnection $c.relay -Port 21117 -WarningAction Ignore).TcpTestSucceeded)") | Out-File -Encoding utf8 "$d\state.txt"
  Get-WinEvent -FilterHashtable @{ LogName = "System"; StartTime = $boot.AddMinutes(-3) } -EA Ignore | ? { $_.ProviderName -match "Service Control Manager|Kernel-General|Kernel-Power|User32|EventLog|Winlogon|Time" } | % { "$($_.TimeCreated.ToString('HH:mm:ss')) $($_.ProviderName) $($_.Id) $($_.LevelDisplayName) $(($_.Message -split "`n")[0])" } | Out-File -Encoding utf8 "$d\events.txt"
  Get-WinEvent -FilterHashtable @{ LogName = "Application"; StartTime = $boot; Level = 1, 2, 3 } -EA Ignore | select -First 60 | % { "$($_.TimeCreated.ToString('HH:mm:ss')) $($_.ProviderName) $($_.Id) $(($_.Message -split "`n")[0..3] -join ' ')" } | Out-File -Encoding utf8 "$d\application.txt"
  $i = 0; Get-ChildItem "C:\Windows\ServiceProfiles\LocalService\AppData\Roaming\$($c.name)\log","C:\Windows\System32\config\systemprofile\AppData\Roaming\$($c.name)\log" -Recurse -Filter *.log -EA Ignore | ? LastWriteTime -gt $boot.AddMinutes(-3) | % { $i++; ("# " + $_.FullName + "`n" + ((Get-Content $_.FullName -Tail 250 -Encoding utf8) -join "`n")).Replace($c.id, "<id>") | Out-File -Encoding utf8 "$d\program-$i.log" }
  & $c.node C:\rdboot\report.js $n $d *>> C:\rdboot\upload.log
}
