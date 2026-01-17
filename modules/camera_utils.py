"""
Camera utilities for macOS to detect OBS Virtual Camera and other cameras.
"""
import subprocess
import re
import cv2
from typing import List, Dict, Tuple, Optional
import platform
import json
import os

# Try to import AVFoundation for better camera detection on macOS
try:
    import AVFoundation
    HAS_AVFOUNDATION = True
except ImportError:
    HAS_AVFOUNDATION = False


def load_manual_camera_mapping():
    """Load manual camera index mapping from JSON file."""
    try:
        mapping_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'camera_mapping.json')
        if os.path.exists(mapping_file):
            with open(mapping_file, 'r') as f:
                data = json.load(f)
                if data.get('use_manual_mapping', False):
                    print("📋 Using manual camera mapping from camera_mapping.json")
                    return data.get('camera_mappings', {})
    except Exception as e:
        print(f"Warning: Could not load camera mapping: {e}")
    return None


class CameraDevice:
    """Represents a camera device."""
    def __init__(self, index, name, is_obs=False):
        self.index = index
        self.name = name
        self.is_obs = is_obs

    def __repr__(self):
        return f"CameraDevice(index={self.index}, name='{self.name}', is_obs={self.is_obs})"


def get_avfoundation_camera_mapping() -> Optional[Dict]:
    """
    Use AVFoundation framework directly to get accurate camera list and their real indices.
    This is more reliable than system_profiler on macOS.

    Returns dict with 'cameras' list and mapping info, or None if AVFoundation not available.
    """
    if not HAS_AVFOUNDATION:
        return None

    try:
        devices = AVFoundation.AVCaptureDevice.devicesWithMediaType_(AVFoundation.AVMediaTypeVideo)

        cameras = []
        for i, device in enumerate(devices):
            name = device.localizedName()
            unique_id = device.uniqueID()
            is_obs = 'OBS' in name.upper() or 'VIRTUAL' in name.upper()

            cameras.append({
                'avf_index': i,  # AVFoundation index
                'name': name,
                'unique_id': unique_id,
                'is_obs': is_obs
            })

        return {'cameras': cameras, 'method': 'avfoundation'}
    except Exception as e:
        print(f"Error using AVFoundation: {e}")
        return None


def get_macos_cameras() -> List[CameraDevice]:
    """
    Get all available cameras on macOS including OBS Virtual Camera.
    Uses system_profiler to get camera names and maps them to OpenCV indices.
    """
    cameras = []

    # Get system cameras using system_profiler
    try:
        result = subprocess.run(
            ['system_profiler', 'SPCameraDataType'],
            capture_output=True,
            text=True,
            check=True,
            timeout=5
        )
        output = result.stdout

        # Parse camera names from system_profiler output
        camera_pattern = r'^\s{4}([^:]+):\s*$'
        system_cameras = []

        for line in output.split('\n'):
            match = re.match(camera_pattern, line)
            if match:
                camera_name = match.group(1).strip()
                system_cameras.append(camera_name)

        print(f"Found {len(system_cameras)} system cameras: {system_cameras}")

        # Try to open cameras by index and match them
        opencv_cameras = []
        for idx in range(10):  # Try indices 0-9
            cap = cv2.VideoCapture(idx, cv2.CAP_AVFOUNDATION)
            if cap.isOpened():
                ret, frame = cap.read()
                if ret:
                    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                    fps = cap.get(cv2.CAP_PROP_FPS)
                    opencv_cameras.append({
                        'index': idx,
                        'width': width,
                        'height': height,
                        'fps': fps,
                        'working': True
                    })
                cap.release()

        print(f"Found {len(opencv_cameras)} OpenCV-accessible cameras at indices: {[c['index'] for c in opencv_cameras]}")

        # Map OpenCV cameras to system cameras
        # The order in system_profiler usually matches OpenCV index order
        for i, opencv_cam in enumerate(opencv_cameras):
            idx = opencv_cam['index']

            # Try to match with system camera
            if i < len(system_cameras):
                camera_name = system_cameras[i]
                is_obs = 'OBS' in camera_name.upper() or 'VIRTUAL' in camera_name.upper()

                # Create descriptive name with resolution and FPS
                display_name = f"{camera_name} - {opencv_cam['width']}x{opencv_cam['height']} @ {opencv_cam['fps']:.0f}fps"
            else:
                # Fallback if we can't match
                display_name = f"Camera {idx} - {opencv_cam['width']}x{opencv_cam['height']} @ {opencv_cam['fps']:.0f}fps"
                is_obs = False

            cameras.append(CameraDevice(idx, display_name, is_obs))

        # If OBS is in system cameras but not in OpenCV cameras, it's being blocked
        obs_in_system = any('OBS' in cam.upper() or 'VIRTUAL' in cam.upper() for cam in system_cameras)
        obs_in_opencv = any(cam.is_obs for cam in cameras)

        if obs_in_system and not obs_in_opencv:
            print("⚠️  OBS Virtual Camera detected in system but not accessible via OpenCV!")
            print("    This is because macOS is limiting OpenCV to only the first few camera devices.")
            print("    Your built-in camera is occupying all available slots.")

    except subprocess.TimeoutExpired:
        print("Timeout while getting system cameras")
    except Exception as e:
        print(f"Error getting macOS cameras: {e}")

    # If no cameras found, fall back to simple index detection
    if not cameras:
        print("Falling back to simple camera detection...")
        for idx in range(3):  # macOS typically allows 0-2
            cap = cv2.VideoCapture(idx, cv2.CAP_AVFOUNDATION)
            if cap.isOpened():
                ret, frame = cap.read()
                if ret:
                    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                    fps = cap.get(cv2.CAP_PROP_FPS)
                    display_name = f"Camera {idx} - {width}x{height} @ {fps:.0f}fps"
                    cameras.append(CameraDevice(idx, display_name, False))
                cap.release()

    return cameras


def get_cameras_for_ui() -> Tuple[List[str], List[int]]:
    """
    Get cameras formatted for UI dropdown.
    Returns: (camera_names, camera_indices)

    For macOS, this will return ALL system cameras with indices 0, 1, 2, ...
    even if some cannot be opened immediately (like OBS when not running).
    """
    if platform.system() == 'Darwin':  # macOS
        # Check for manual camera mapping first
        manual_mapping = load_manual_camera_mapping()

        # Get camera names from AVFoundation
        avf_mapping = get_avfoundation_camera_mapping()
        if avf_mapping:
            camera_names = []
            camera_indices = []
            import time

            if manual_mapping:
                # Use manual mapping
                print(f"📷 Using MANUAL camera mapping...")
                for cam in avf_mapping['cameras']:
                    name = cam['name']
                    is_obs = cam['is_obs']

                    # Find manual index for this camera
                    manual_idx = None
                    for map_name, map_idx in manual_mapping.items():
                        if map_name in name or name in map_name:
                            manual_idx = map_idx
                            break

                    if manual_idx is not None:
                        idx = manual_idx
                        marker = "🎥" if is_obs else "📷"
                        display_name = f"{marker} {name} (Index {idx})"
                        camera_names.append(display_name)
                        camera_indices.append(idx)
                        print(f"   {marker} {name} → OpenCV index {idx} (manual)")
                    else:
                        print(f"   ⚠️  {name} - no manual mapping found")

                if camera_names:
                    return camera_names, camera_indices
            else:
                # Auto-detect and test
                print(f"📷 Auto-detecting cameras (AVFoundation + OpenCV test)...")
                for cam in avf_mapping['cameras']:
                    idx = cam['avf_index']
                    name = cam['name']
                    is_obs = cam['is_obs']

                    print(f"   Testing index {idx}: {name}...", end=" ")
                    try:
                        test_cap = cv2.VideoCapture(idx, cv2.CAP_AVFOUNDATION)
                        working = False

                        if test_cap.isOpened():
                            ret, frame = test_cap.read()
                            if ret and frame is not None:
                                working = True
                                width, height = frame.shape[1], frame.shape[0]
                                print(f"✓ ({width}x{height})")
                            else:
                                print(f"⚠ no frame")
                        else:
                            print(f"✗ cannot open")

                        test_cap.release()

                        if working:
                            marker = "🎥" if is_obs else "📷"
                            display_name = f"{marker} {name} (Index {idx})"
                            camera_names.append(display_name)
                            camera_indices.append(idx)

                    except Exception as e:
                        print(f"✗ error: {e}")

                    time.sleep(0.1)

                if camera_names:
                    print(f"✓ Found {len(camera_names)} working cameras")
                    return camera_names, camera_indices

        # Get system cameras from system_profiler
        system_cameras = []
        try:
            result = subprocess.run(
                ['system_profiler', 'SPCameraDataType'],
                capture_output=True,
                text=True,
                check=True,
                timeout=5
            )
            output = result.stdout
            camera_pattern = r'^\s{4}([^:]+):\s*$'

            for line in output.split('\n'):
                match = re.match(camera_pattern, line)
                if match:
                    camera_name = match.group(1).strip()
                    system_cameras.append(camera_name)
        except Exception as e:
            print(f"Could not get system cameras: {e}")

        # If we found system cameras, use them with indices 0, 1, 2, ...
        if system_cameras:
            camera_names = []
            camera_indices = []
            for idx, name in enumerate(system_cameras):
                # Mark OBS cameras clearly
                if 'OBS' in name.upper() or 'VIRTUAL' in name.upper():
                    display_name = f"🎥 {name} (Index {idx})"
                else:
                    display_name = f"{name} (Index {idx})"
                camera_names.append(display_name)
                camera_indices.append(idx)

            print(f"📷 Detected {len(system_cameras)} system cameras for UI dropdown")
            return camera_names, camera_indices

        # Fallback to OpenCV detection
        cameras = get_macos_cameras()
        if cameras:
            camera_names = [f"{cam.name} ({cam.index})" for cam in cameras]
            camera_indices = [cam.index for cam in cameras]
            return camera_names, camera_indices
    else:
        # For non-macOS, use the old method
        from cv2_enumerate_cameras import enumerate_cameras
        try:
            available_cameras = enumerate_cameras()
            cameras = [
                CameraDevice(
                    index=cam.index,
                    name=f"{cam.name} ({cam.index})",
                    is_obs=False
                )
                for cam in available_cameras
            ]
            if cameras:
                camera_names = [f"{cam.name} ({cam.index})" for cam in cameras]
                camera_indices = [cam.index for cam in cameras]
                return camera_names, camera_indices
        except Exception as e:
            print(f"Error with cv2_enumerate_cameras: {e}")

    # Ultimate fallback
    return ["Default Camera (0)"], [0]


def open_camera_by_name(camera_name_or_index, backend=cv2.CAP_AVFOUNDATION):
    """
    Open a camera by name or index using OpenCV.

    Args:
        camera_name_or_index: Either an integer index or a camera name string
        backend: OpenCV backend to use (default: CAP_AVFOUNDATION for macOS)

    Returns:
        cv2.VideoCapture object if successful, None otherwise
    """
    # Simple logging
    if isinstance(camera_name_or_index, int):
        print(f"📷 Opening OpenCV camera index: {camera_name_or_index}")

    # Just use OpenCV directly - it works on your system!
    if isinstance(camera_name_or_index, int):
        cap = cv2.VideoCapture(camera_name_or_index, backend)
        if cap.isOpened():
            return cap

    return None
