# OBS Virtual Camera Fix for macOS

## Problem
On macOS, OpenCV's AVFoundation backend sometimes doesn't correctly map camera indices. Even though the system shows OBS Virtual Camera at index 1, when opening cameras with `cv2.VideoCapture(0)`, `cv2.VideoCapture(1)`, and `cv2.VideoCapture(2)`, they may all show the built-in camera instead of the respective cameras.

## What Was Changed

### 1. Updated `modules/camera_utils.py`
Added three new functions:
- `get_avfoundation_camera_mapping()`: Uses PyObjC to directly query AVFoundation for accurate camera info
- `open_camera_by_name()`: Opens cameras more reliably by verifying the feed
- Enhanced `get_cameras_for_ui()`: Now tries AVFoundation first before falling back to system_profiler

### 2. Updated `modules/ui.py`
- Imported `open_camera_by_name` function
- Updated all `cv2.VideoCapture(camera_index)` calls to use `open_camera_by_name(camera_index)` with fallback
- This happens in 3 locations:
  - `LiveSwapWorker.process_loop()` initial setup (line ~79)
  - `LiveSwapWorker.process_loop()` resolution change handler (line ~91)
  - Legacy camera switching code (line ~1532)

## Testing

### Test 1: Verify AVFoundation Detection
Run from your GUI app (which has camera permissions):
```bash
./env/bin/python verify_camera_indices.py
```

This will:
- List all cameras detected by AVFoundation
- Try to open each one and save a snapshot
- Help you verify which index shows which camera

### Test 2: Check Your GUI
1. Start OBS and enable Virtual Camera
2. Run your main app: `./env/bin/python run.py`
3. In the camera dropdown, you should now see:
   - MacBook Pro Camera (Index 0)
   - 🎥 OBS Virtual Camera (Index 1)
   - iPhone Camera (Index 2)
4. Select OBS Virtual Camera
5. Verify it shows the OBS feed (not the built-in camera)

## If It Still Doesn't Work

### Option 1: Check OBS Settings
1. Open OBS
2. Go to Tools → Start Virtual Camera
3. Look for any settings about virtual camera "slot" or "device index"

### Option 2: Restart Order
1. Quit OBS
2. Restart your Mac
3. Start OBS first (before any other camera app)
4. Then start your app

### Option 3: Check Camera Permissions
System Settings → Privacy & Security → Camera
- Ensure your terminal/IDE has camera access
- Ensure Python has camera access

### Option 4: Debug Camera Feeds
If you want to see exactly what each index shows, temporarily add this to your UI code:
```python
# At the start of process_loop
import cv2
for test_idx in range(3):
    cap = cv2.VideoCapture(test_idx, cv2.CAP_AVFOUNDATION)
    if cap.isOpened():
        ret, frame = cap.read()
        if ret:
            cv2.imwrite(f"debug_idx{test_idx}.jpg", frame)
            print(f"Saved debug_idx{test_idx}.jpg")
        cap.release()
```

Then check those images to see which index actually has OBS.

## Alternative: PyAV (if OpenCV continues to fail)
If OpenCV's AVFoundation backend continues to have issues, you can try using PyAV:
```bash
./env/bin/pip install av
```

Then modify camera opening to use PyAV instead of OpenCV for capture. This is a more invasive change but PyAV often works better with virtual cameras on macOS.

## System Info
Your cameras (as detected by AVFoundation):
- Index 0: MacBook Pro Camera (UUID: 6C707041-05AC-0010-0006-000000000001)
- Index 1: OBS Virtual Camera (UUID: 7626645E-4425-469E-9D8B-97E0FA59AC75) ✅
- Index 2: Heng's iPhone Camera (UUID: 858ABA5C-3094-43DE-B360-42F800000001)

## What Likely Worked on Your Previous Mac
On your previous Mac, one of these was probably true:
1. The cameras were enumerated in a different order
2. You were using a different OpenCV build
3. macOS version differences
4. The OBS Virtual Camera plugin was installed/configured differently

The new `open_camera_by_name()` function should make it work consistently regardless of these variations.
