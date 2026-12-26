# Add required assemblies for GUI folder selection
Add-Type -AssemblyName System.Windows.Forms

function Show-InfoPopup($message) {
    [System.Windows.Forms.MessageBox]::Show($message, "Information", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Information)
}

function Select-FolderDialog($description) {
    $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
    $dialog.Description = $description
    $dialog.ShowNewFolderButton = $true
    if ($dialog.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
        return $dialog.SelectedPath
    } else {
        Write-Error "No folder selected. Exiting script."
        exit
    }
}

# Inform user about selecting the source wallpaper folder
Show-InfoPopup "You will now select your wallpaper folder. Please choose the folder containing your wallpapers."

# Prompt user to select the source wallpaper folder
$wallpaperFolder = Select-FolderDialog "Select your wallpaper folder"

# Inform user about selecting the destination base folder
Show-InfoPopup "You will now select the destination folder. This is where the sorted wallpapers folder will be created."

# Prompt user to select the destination base folder
$destinationBase = Select-FolderDialog "Select where you want the sorted wallpapers folder created"

# Set the sorted folder name
$sortedBasePath = Join-Path $destinationBase "Sorted Wallpapers" |
    ForEach-Object { $_ + '\' }

#Current Location of Wallpapers
$currentWallpapers = Get-ChildItem -Path $wallpaperFolder

# Define resolution thresholds
$720Threshold = 720
$1080Threshold = 1080
$1440Threshold = 1440
$3840Threshold = 2160

$errors = @()
$errorFolder = $sortedBasePath + "Error"
New-Item -Path $errorFolder -ItemType Directory -Force

foreach ($mainFolder in $currentWallpapers){
    $newMainFolderPath = $sortedBasePath  + $mainFolder.Name
    New-Item -Path $newMainFolderPath -ItemType Directory -Force

    $folders = Get-ChildItem -Path $mainFolder

    foreach ($subfolder in $folders){
        $workingPath = $newMainFolderPath + "\" + $subfolder.Name

        $images = Get-ChildItem -Path $subfolder -File

        # Create folders for different resolutions
        $720Folder = $workingPath + "\720"
        $1080Folder = $workingPath + "\1080"
        $1440Folder = $workingPath + "\1440"
        $3840Folder = $workingPath + "\3840"
        $5KFolder = $workingPath + "\5K"
    
        # Create the folders if they don't exist
        New-Item -Path $720Folder, $1080Folder, $1440Folder, $3840Folder, $5KFolder -ItemType Directory -Force
        
        try {
            # Move images to the appropriate folders based on resolution
            foreach ($image in $images) {
                $imageData = [System.IO.File]::ReadAllBytes($image)
                $stream = [System.IO.MemoryStream]::new($imageData)
                $processImage = [System.Drawing.Image]::FromStream($stream)

                $resolution = $processImage.Height
        
                if ($resolution -le $720Threshold) {
                    Copy-Item -Path $image.FullName -Destination $720Folder
                } 
                elseif ($resolution -le $1080Threshold) {
                    Copy-Item -Path $image.FullName -Destination $1080Folder
                } 
                elseif ($resolution -le $1440Threshold) {
                    Copy-Item -Path $image.FullName -Destination $1440Folder
                }
                elseif ($resolution -le $3840Threshold) {
                    Copy-Item -Path $image.FullName -Destination $3840Folder
                }
                else {
                    Copy-Item -Path $image.FullName -Destination $5KFolder
                }
            
                $stream.Close()
            }
        }
        catch
        {
            $errors += $image
            Copy-Item -Path $image.FullName -Destination $errorFolder
        }
    }
}

Write-Output "-------------------------"
Write-Output "The Following files failed to be sorted automatically"
Write-Output "-------------------------"
foreach ($imageError in $errors){
    Write-Output $imageError
}

# Remove the error folder if it is empty
if ((Get-ChildItem -Path $errorFolder -File -Recurse | Measure-Object).Count -eq 0) {
    Remove-Item -Path $errorFolder -Force
}