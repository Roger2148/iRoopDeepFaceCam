# OBS Virtual Camera Fix - Complete Report

## 🎉 SUCCESS! OBS Virtual Camera Now Working on macOS

---

## The Problem

On macOS, the application could detect the **OBS Virtual Camera** name from the system, but when selected, it would **always show the built-in camera** instead of the actual OBS feed. All three camera options (Built-in, OBS, iPhone) showed the same built-in camera with different FPS settings.

---

## Root Causes (Multiple Issues)

### Issue #1: Missing AVFoundation Backend Specification
**Location**: `modules/ui.py` lines 82, 93, 1534

**Problem**: The fallback camera opening code was missing the `cv2.CAP_AVFOUNDATION` backend parameter.

```python
# ❌ WRONG - Uses default backend
self.camera = cv2.VideoCapture(self.camera_index)

# ✅ CORRECT - Explicitly uses AVFoundation
self.camera = cv2.VideoCapture(self.camera_index, cv2.CAP_AVFOUNDATION)
```

**Why it matters**: On macOS, OpenCV needs the AVFoundation backend explicitly specified to properly enumerate and access multiple cameras.

---

### Issue #2: Camera Index Mismatch
**Location**: Camera enumeration vs actual OpenCV indices

**Problem**: The camera order reported by macOS `system_profiler` doesn't always match OpenCV's internal camera indexing.

**What macOS reported** (AVFoundation order):
- Index 0: OBS Virtual Camera
- Index 1: MacBook Pro Camera
- Index 2: iPhone Camera

**What OpenCV actually used**:
- Index 0: MacBook Pro Camera (built-in)
- Index 1: OBS Virtual Camera ✅
- Index 2: iPhone Camera

**Solution**: Created a manual camera mapping system (`camera_mapping.json`) to override the automatic detection with verified indices.

---

### Issue #3: Missing Index in Camera Display Names
**Location**: `modules/camera_utils.py` - `get_cameras_for_ui()` function

**Problem**: Camera names were displayed as `"🎥 OBS Virtual Camera"` without the index number. The UI code expected format like `"🎥 OBS Virtual Camera (Index 1)"` and tried to parse the index from the string.

**Error**:
```
Could not parse camera index from '🎥 OBS Virtual Camera',
using default 0: invalid literal for int()
```

**Solution**: Updated display names to include the index:
```python
display_name = f"{marker} {name} (Index {idx})"
# Result: "🎥 OBS Virtual Camera (Index 1)"
```

---

### Issue #4: Camera Not Switching After App Start
**Location**: `modules/ui.py` - `update_camera_resolution()` function

**Problem**: When changing cameras in the dropdown, the worker thread only changed **resolution**, not the actual **camera**. The camera was only opened once at startup.

**What happened**:
1. User selects OBS camera
2. Code correctly set `modules.globals.camera_index = 1`
3. Called `worker.set_resolution()` - only changed resolution on camera 0!
4. Camera 0 (built-in) kept showing

**Solution**: Added `switch_camera()` method to the worker to trigger camera reopening:
```python
def switch_camera(self, camera_index):
    """Switch to a different camera index"""
    self.camera_index = camera_index
    self.change_res_flag = True  # Triggers camera reopening
```

---

## The Solution (Step-by-Step)

### 1. Created Manual Camera Mapping System
**File**: `camera_mapping.json`
```json
{
  "use_manual_mapping": true,
  "camera_mappings": {
    "MacBook Pro Camera": 0,
    "OBS Virtual Camera": 1,
    "iPhone Camera": 2
  }
}
```

This allows manually specifying which OpenCV index corresponds to each camera, bypassing auto-detection issues.

---

### 2. Updated Camera Detection Code
**File**: `modules/camera_utils.py`

Added manual mapping loader and updated `get_cameras_for_ui()` to:
- Load manual mappings from `camera_mapping.json`
- Use those indices instead of AVFoundation indices
- Include index in display names: `"🎥 OBS Virtual Camera (Index 1)"`

---

### 3. Fixed Camera Opening Code
**File**: `modules/ui.py`

Updated three locations to include `cv2.CAP_AVFOUNDATION` backend:
- Line 82: Initial camera setup fallback
- Line 93: Resolution change fallback
- Line 1534: Legacy mode camera opening

---

### 4. Added Camera Switching Support
**File**: `modules/ui.py`

- Added `switch_camera()` method to `LiveSwapWorker` class
- Updated `update_camera_resolution()` to call `worker.switch_camera()` instead of just `worker.set_resolution()`

This ensures changing the camera dropdown actually reopens the camera with the new index.

---

## Tools Created

### 1. Camera Index Finder GUI
**File**: `camera_selector.py`

A simple GUI tool that lets you:
- See all cameras detected by macOS AVFoundation
- Type any camera index (0-20)
- Test that index and see live video
- Find which OpenCV index shows which camera

**Usage**:
```bash
./env/bin/python camera_selector.py
```

This tool was crucial for discovering that OBS was actually at index 1, not index 0.

---

### 2. Manual Mapping Setup Script
**File**: `setup_camera_mapping.py`

Helps create the correct `camera_mapping.json` by:
- Detecting all cameras
- Testing OpenCV indices
- Saving preview images
- Generating example configuration

---

## Key Technical Insights

### Why This Was Hard to Debug

1. **Multiple layers of abstraction**: Camera detection → UI dropdown → Worker thread → OpenCV
2. **Misleading logs**: Early logging showed wrong camera names due to AVFoundation index mismatch
3. **macOS-specific behavior**: Camera enumeration order depends on:
   - Which apps started first
   - System boot order
   - USB connection timing
4. **Thread timing**: Worker starts before camera selection, making hot-swapping tricky

### Why OpenCV Index ≠ AVFoundation Index

OpenCV's AVFoundation backend enumerates cameras in a different order than macOS's native APIs. The order can change based on:
- When OBS Virtual Camera was started
- What other camera apps are running
- System state at app launch

**The only reliable method**: Test each index manually and create a mapping.

---

## How to Maintain This Fix

### If Camera Order Changes

If cameras appear in wrong order after restart/reboot:

1. Run the camera selector tool:
   ```bash
   ./env/bin/python camera_selector.py
   ```

2. Test each index to find which shows which camera

3. Update `camera_mapping.json` with correct indices

### For Future macOS Updates

If a macOS update breaks camera detection:
- The manual mapping system bypasses auto-detection
- Simply re-run `camera_selector.py` to find new indices
- Update `camera_mapping.json`
- No code changes needed!

---

## Final Configuration

**camera_mapping.json** (verified working):
```json
{
  "use_manual_mapping": true,
  "camera_mappings": {
    "MacBook Pro Camera": 0,
    "OBS Virtual Camera": 1,
    "iPhone Camera": 2
  }
}
```

**Key Code Changes**:
- Added manual mapping support in `modules/camera_utils.py`
- Fixed backend specification in `modules/ui.py` (3 locations)
- Added camera switching in `LiveSwapWorker`
- Updated camera display names to include indices

---

## Success Criteria ✅

- ✅ OBS Virtual Camera appears in dropdown
- ✅ Selecting OBS shows actual OBS feed (not built-in camera)
- ✅ All three cameras work independently
- ✅ Camera switching works in real-time
- ✅ Manual mapping system allows fixing future issues

---

## Files Modified

### Core Files (3)
- `modules/camera_utils.py` - Camera detection and mapping
- `modules/ui.py` - Camera opening and switching
- `camera_mapping.json` - Manual index configuration (created)

### Diagnostic Tools (2)
- `camera_selector.py` - Interactive camera index finder (created)
- `setup_camera_mapping.py` - Mapping configuration helper (created)

### Dependencies Added
- `pyobjc-framework-AVFoundation` - macOS native camera detection
- `pyobjc-framework-Quartz` - Video frame handling

---

## Quick Reference

### Test Camera Indices
```bash
./env/bin/python camera_selector.py
```

### Update Camera Mapping
Edit `camera_mapping.json`:
```json
{
  "use_manual_mapping": true,
  "camera_mappings": {
    "Camera Name": OpenCV_Index
  }
}
```

### Verify Setup
```bash
./env/bin/python run.py
# Should print:
# 📋 Using manual camera mapping from camera_mapping.json
# 📷 Using MANUAL camera mapping...
```

---

**Result**: OBS Virtual Camera fully working on macOS! 🎉

**Date Fixed**: January 18, 2026
**Platform**: macOS (Darwin)
**OpenCV Backend**: AVFoundation
