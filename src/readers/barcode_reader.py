import cv2
import numpy as np
from pyzbar import pyzbar
from typing import Tuple, Optional, Any


class BarcodeReader:
    def __init__(self):
        # We no longer need cv2.barcode.BarcodeDetector()
        pass

    def detect_and_draw(self, frame: np.ndarray, inventory: Any = None, mode: str = "") -> Tuple[np.ndarray, str]:
        display_frame = frame.copy()
        data, bbox = self.detect_and_decode(frame)

        if data:
            if bbox is not None:
                pts = bbox.astype(int)
                cv2.polylines(display_frame, [pts], True, (0, 255, 0), 2)
                cv2.putText(display_frame, str(data), (pts[0][0], pts[0][1] - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            return display_frame, f"Read: {data}"

        return display_frame, "Scanning for barcode..."

    def detect_and_decode(self, frame: np.ndarray) -> Tuple[Optional[str], Optional[np.ndarray]]:
        if frame is None: return None, None

        # PyZbar works best on grayscale
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # Decode returns a list of objects
        barcodes = pyzbar.decode(gray)

        for barcode in barcodes:
            if barcode.type != 'QRCODE':
                # Extract data as string
                data = barcode.data.decode("utf-8")

                # Get bounding box points
                # PyZbar provides 'polygon' points [(x,y), (x,y), (x,y), (x,y)]
                if barcode.polygon:
                    pts = np.array(barcode.polygon, dtype=np.int32)
                    return data, pts

        return None, None