param([Parameter(Mandatory)][int]$BrowserProcessId, [Parameter(Mandatory)][string]$AppName)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$element = [System.Windows.Automation.AutomationElement]
$scope = [System.Windows.Automation.TreeScope]
$processMatch = [System.Windows.Automation.PropertyCondition]::new($element::ProcessIdProperty, $BrowserProcessId)
$installButton = [System.Windows.Automation.AndCondition]::new(
    [System.Windows.Automation.PropertyCondition]::new($element::NameProperty, 'Install'),
    [System.Windows.Automation.PropertyCondition]::new($element::ControlTypeProperty, [System.Windows.Automation.ControlType]::Button)
)
$addressButton = [System.Windows.Automation.AndCondition]::new(
    [System.Windows.Automation.PropertyCondition]::new($element::NameProperty, "Install $AppName"),
    [System.Windows.Automation.PropertyCondition]::new($element::ControlTypeProperty, [System.Windows.Automation.ControlType]::Button)
)
$clickedAddress = $false
for ($attempt = 0; $attempt -lt 25; $attempt++) {
    $windows = $element::RootElement.FindAll($scope::Children, $processMatch)
    foreach ($window in $windows) {
        $button = $window.FindFirst($scope::Descendants, $installButton)
        if ($null -eq $button -or $button.Current.IsOffscreen) {
            if (-not $clickedAddress) {
                $address = $window.FindFirst($scope::Descendants, $addressButton)
                if ($null -ne $address -and -not $address.Current.IsOffscreen) {
                    $address.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
                    $clickedAddress = $true
                }
            }
            continue
        }
        $shortcutBox = $window.FindFirst($scope::Descendants, [System.Windows.Automation.PropertyCondition]::new(
            $element::NameProperty, 'Create desktop shortcut'
        ))
        if ($null -ne $shortcutBox) {
            $toggle = $shortcutBox.GetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern)
            if ($toggle.Current.ToggleState -eq [System.Windows.Automation.ToggleState]::On) { $toggle.Toggle() }
        }
        $button.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
        Write-Output 'Confirmed the native application install dialog.'
        exit 0
    }
    Start-Sleep -Milliseconds 200
}
$names = foreach ($window in $windows) {
    $buttons = $window.FindAll($scope::Descendants, [System.Windows.Automation.PropertyCondition]::new(
        $element::ControlTypeProperty, [System.Windows.Automation.ControlType]::Button
    ))
    foreach ($candidate in $buttons) {
        if (-not $candidate.Current.IsOffscreen -and $candidate.Current.Name -match 'install|save|app') {
            $candidate.Current.Name
        }
    }
}
throw "No native Install button in the disposable browser. Related visible controls: $($names -join ', ')."
