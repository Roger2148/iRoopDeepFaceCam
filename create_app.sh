#!/bin/bash
# Create macOS .app bundle for iRoopDeepFaceCam

APP_NAME="iRoopDeepFaceCam"
APP_DIR="$APP_NAME.app"
CONTENTS_DIR="$APP_DIR/Contents"
MACOS_DIR="$CONTENTS_DIR/MacOS"
RESOURCES_DIR="$CONTENTS_DIR/Resources"

echo "Creating macOS application bundle..."

# Remove old app if exists
if [ -d "$APP_DIR" ]; then
    echo "Removing old application..."
    rm -rf "$APP_DIR"
fi

# Create directory structure
echo "Creating directory structure..."
mkdir -p "$MACOS_DIR"
mkdir -p "$RESOURCES_DIR"

# Create Info.plist
echo "Creating Info.plist..."
cat > "$CONTENTS_DIR/Info.plist" << 'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleDevelopmentRegion</key>
    <string>en</string>
    <key>CFBundleExecutable</key>
    <string>launch</string>
    <key>CFBundleIdentifier</key>
    <string>com.iroop.deepfacecam</string>
    <key>CFBundleInfoDictionaryVersion</key>
    <string>6.0</string>
    <key>CFBundleName</key>
    <string>iRoopDeepFaceCam</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>1.0</string>
    <key>CFBundleVersion</key>
    <string>1</string>
    <key>LSMinimumSystemVersion</key>
    <string>10.13</string>
    <key>NSHighResolutionCapable</key>
    <true/>
    <key>NSCameraUsageDescription</key>
    <string>iRoopDeepFaceCam needs access to your camera for face swapping.</string>
    <key>NSMicrophoneUsageDescription</key>
    <string>iRoopDeepFaceCam may need microphone access.</string>
</dict>
</plist>
EOF

# Create launcher script
echo "Creating launcher script..."
cat > "$MACOS_DIR/launch" << 'EOF'
#!/bin/bash

# Get the directory where the app bundle is located
APP_DIR="$(cd "$(dirname "$0")/../../.." && pwd)"
PROJECT_DIR="$(dirname "$APP_DIR")"

# Change to project directory
cd "$PROJECT_DIR"

# Activate virtual environment and run
if [ -f "env/bin/python" ]; then
    ./env/bin/python run.py --execution-provider coreml
else
    echo "Error: Virtual environment not found!"
    echo "Please run this from the iRoopDeepFaceCam directory"
    read -p "Press Enter to exit..."
    exit 1
fi
EOF

# Make launcher executable
chmod +x "$MACOS_DIR/launch"

# Create icon (optional - you can replace this with a custom icon later)
# For now, we'll use the default Python icon
echo "Creating icon..."
# Try to find a Python icon or use system icon
if [ -f "/System/Library/CoreServices/CoreTypes.bundle/Contents/Resources/ExecutableBinaryIcon.icns" ]; then
    cp "/System/Library/CoreServices/CoreTypes.bundle/Contents/Resources/ExecutableBinaryIcon.icns" "$RESOURCES_DIR/AppIcon.icns"
fi

echo ""
echo "✅ Application bundle created: $APP_DIR"
echo ""
echo "You can now:"
echo "  1. Double-click '$APP_DIR' to launch the application"
echo "  2. Drag it to your Applications folder"
echo "  3. Drag it to your Dock for quick access"
echo ""
echo "Note: The app bundle must stay in this directory (next to env/ folder)"
echo "      If you move it elsewhere, it won't find the virtual environment."
echo ""
