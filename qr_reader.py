import cv2
import numpy as np
from typing import Optional, Tuple

class QRReader:
    def __init__(self):
        self.detector = cv2.QRCodeDetector()

    def detect_and_decode(self, frame: np.ndarray) -> Tuple[Optional[str], Optional[np.ndarray]]:
        """Standard QR detection returning data and bounding box."""
        data, bbox, _ = self.detector.detectAndDecode(frame)
        if data and bbox is not None:
            return data, bbox
        return None, None

    def detect_and_draw(self, frame: np.ndarray, inventory_ref, current_mode: str) -> Tuple[np.ndarray, str]:
        """
        Draws the QR bounding box and returns the status.
        Matches the BarcodeReader interface for GUI compatibility.
        """
        data, bbox = self.detect_and_decode(frame)

        if data and bbox is not None:
            # Draw the QR box (Green for QR)
            pts = np.asarray(bbox).reshape(-1, 2).astype(np.int32)
            cv2.polylines(frame, [pts], True, (0, 255, 0), 2)

            # Inventory Lookup
            item = inventory_ref.get_item(data)
            status = f"QR: {data} - {item[1]}" if item else f"QR: {data} - Unknown"
            return frame, status

        return frame, "Scanning for QR..."