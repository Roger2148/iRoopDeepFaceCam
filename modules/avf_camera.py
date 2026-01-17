"""
Native AVFoundation camera capture for macOS.
This bypasses OpenCV's buggy AVFoundation backend and directly uses macOS APIs.
"""
import numpy as np
import platform
from ctypes import c_void_p

if platform.system() != 'Darwin':
    raise ImportError("AVFoundation camera only works on macOS")

try:
    import AVFoundation
    import Quartz
    import objc
    from Foundation import NSObject
    HAS_AVFOUNDATION = True
except ImportError:
    HAS_AVFOUNDATION = False
    raise ImportError("Install with: pip install pyobjc-framework-AVFoundation pyobjc-framework-Quartz")


class AVFCameraCapture:
    """
    Native AVFoundation camera capture.
    Works like cv2.VideoCapture but uses macOS AVFoundation directly.
    """

    def __init__(self, device_index_or_uuid):
        """
        Initialize camera capture.

        Args:
            device_index_or_uuid: Either an integer index or UUID string
        """
        self.device = None
        self.session = None
        self.output = None
        self.latest_frame = None
        self.is_open = False

        # Get the device
        devices = AVFoundation.AVCaptureDevice.devicesWithMediaType_(AVFoundation.AVMediaTypeVideo)

        if isinstance(device_index_or_uuid, int):
            if 0 <= device_index_or_uuid < len(devices):
                self.device = devices[device_index_or_uuid]
        else:
            # Search by UUID
            for device in devices:
                if device.uniqueID() == device_index_or_uuid:
                    self.device = device
                    break

        if not self.device:
            print(f"Could not find camera: {device_index_or_uuid}")
            return

        # Create capture session
        try:
            self.session = AVFoundation.AVCaptureSession.alloc().init()

            # Create device input
            error = None
            device_input = AVFoundation.AVCaptureDeviceInput.deviceInputWithDevice_error_(
                self.device, objc.nil
            )

            if not device_input:
                print("Could not create device input")
                return

            # Add input to session
            if self.session.canAddInput_(device_input):
                self.session.addInput_(device_input)
            else:
                print("Could not add input to session")
                return

            # Create output
            self.output = AVFoundation.AVCaptureVideoDataOutput.alloc().init()

            # Set pixel format to BGRA (easiest to convert to numpy)
            self.output.setVideoSettings_({
                'kCVPixelBufferPixelFormatTypeKey': Quartz.kCVPixelFormatType_32BGRA
            })

            # Create delegate for frame callbacks
            self.delegate = FrameDelegate.alloc().init()
            self.delegate.parent = self

            # Set up dispatch queue for callbacks
            queue = objc.objc.dispatch_queue_create(b"VideoQueue", None)
            self.output.setSampleBufferDelegate_queue_(self.delegate, queue)

            # Add output to session
            if self.session.canAddOutput_(self.output):
                self.session.addOutput_(self.output)
            else:
                print("Could not add output to session")
                return

            # Start session
            self.session.startRunning()
            self.is_open = True

            print(f"✓ Opened camera: {self.device.localizedName()}")

        except Exception as e:
            print(f"Error setting up AVFoundation capture: {e}")
            self.is_open = False

    def isOpened(self):
        """Check if camera is open."""
        return self.is_open and self.session and self.session.isRunning()

    def read(self):
        """
        Read a frame from the camera.
        Returns: (success, frame) tuple like cv2.VideoCapture
        """
        if not self.isOpened():
            return False, None

        # Wait a bit for frame if we don't have one yet
        import time
        max_wait = 1.0  # 1 second
        wait_interval = 0.01
        waited = 0

        while self.latest_frame is None and waited < max_wait:
            time.sleep(wait_interval)
            waited += wait_interval

        if self.latest_frame is None:
            return False, None

        # Return copy of latest frame
        frame = self.latest_frame.copy()
        return True, frame

    def release(self):
        """Release the camera."""
        if self.session:
            self.session.stopRunning()
        self.is_open = False

    def get(self, prop_id):
        """Get camera property (partial cv2 compatibility)."""
        # Basic implementation for common properties
        if not self.latest_frame is None:
            if prop_id == 3:  # CAP_PROP_FRAME_WIDTH
                return float(self.latest_frame.shape[1])
            elif prop_id == 4:  # CAP_PROP_FRAME_HEIGHT
                return float(self.latest_frame.shape[0])
        return 0.0

    def set(self, prop_id, value):
        """Set camera property (no-op for now)."""
        return False

    def grab(self):
        """Grab next frame (no-op, we're always capturing)."""
        return True

    def getBackendName(self):
        """Get backend name."""
        return "AVFOUNDATION_NATIVE"


class FrameDelegate(NSObject):
    """Delegate to receive frame callbacks from AVFoundation."""

    def captureOutput_didOutputSampleBuffer_fromConnection_(self, output, sample_buffer, connection):
        """Called when a new frame is available."""
        try:
            # Get image buffer from sample buffer
            image_buffer = AVFoundation.CMSampleBufferGetImageBuffer(sample_buffer)

            # Lock the buffer
            Quartz.CVPixelBufferLockBaseAddress(image_buffer, 0)

            # Get buffer info
            width = Quartz.CVPixelBufferGetWidth(image_buffer)
            height = Quartz.CVPixelBufferGetHeight(image_buffer)
            bytes_per_row = Quartz.CVPixelBufferGetBytesPerRow(image_buffer)
            base_address = Quartz.CVPixelBufferGetBaseAddress(image_buffer)

            # Convert to numpy array
            # Format is BGRA, we'll convert to BGR to match OpenCV
            buffer_data = objc.objc_object(c_void_p=base_address)
            frame = np.frombuffer(buffer_data, dtype=np.uint8, count=bytes_per_row * height)
            frame = frame.reshape((height, bytes_per_row // 4, 4))

            # Convert BGRA to BGR (drop alpha channel)
            frame = frame[:, :width, :3]  # Take only BGR channels

            # Store in parent
            if hasattr(self, 'parent'):
                self.parent.latest_frame = frame

            # Unlock the buffer
            Quartz.CVPixelBufferUnlockBaseAddress(image_buffer, 0)

        except Exception as e:
            print(f"Error in frame callback: {e}")


def list_avf_cameras():
    """List all available AVFoundation cameras."""
    devices = AVFoundation.AVCaptureDevice.devicesWithMediaType_(AVFoundation.AVMediaTypeVideo)
    cameras = []
    for i, device in enumerate(devices):
        cameras.append({
            'index': i,
            'name': device.localizedName(),
            'uuid': device.uniqueID()
        })
    return cameras


if __name__ == "__main__":
    print("Available cameras:")
    for cam in list_avf_cameras():
        print(f"  {cam['index']}: {cam['name']}")

    print("\nTesting camera 1 (should be OBS)...")
    cap = AVFCameraCapture(1)

    if cap.isOpened():
        print("Reading frame...")
        ret, frame = cap.read()
        if ret:
            print(f"✓ Got frame: {frame.shape}")
            import cv2
            cv2.imwrite("avf_test.jpg", frame)
            print("Saved to avf_test.jpg")
        cap.release()
