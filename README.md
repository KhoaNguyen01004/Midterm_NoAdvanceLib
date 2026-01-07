# Inventory Management System

A computer vision-powered inventory management system that uses real-time barcode and QR code detection to streamline retail operations. Built with Python and OpenCV, this application provides an intuitive GUI for managing inventory, processing sales, and generating analytics.

## Features

- **Real-time Detection**: Live video feed with automatic barcode and QR code scanning
- **Dual Detection Modes**: Switch between barcode and QR code detection
- **Inventory Management**: Add, edit, delete, and track inventory items
- **Sales Processing**: Process sales transactions with automatic inventory updates
- **Analytics Dashboard**: View sales trends, profit analysis, and business insights
- **Data Persistence**: JSON-based storage for inventory and sales data
- **User-friendly GUI**: Modern Tkinter interface with responsive design

## Technologies Used

### Core Technologies
- **Python 3.x**: Primary programming language
- **OpenCV (cv2)**: Computer vision library for image processing and video capture
- **Tkinter**: GUI framework for the desktop application
- **NumPy**: Array operations and image manipulation
- **PIL (Pillow)**: Image processing and format conversion

### Detection Libraries
- **PyZbar**: Barcode detection and decoding (supports multiple formats like Code128, Code39, EAN, etc.)
- **OpenCV QRCodeDetector**: QR code detection and decoding

### Additional Libraries
- **Matplotlib**: Data visualization for analytics charts
- **Tkcalendar**: Date picker widgets for expiry date management
- **Winsound**: Audio feedback for successful scans
- **JSON**: Data storage and retrieval
- **CSV**: Data export functionality

## How Detection Works

### QR Code Detection
The system uses OpenCV's built-in QRCodeDetector for QR code detection:

1. **Frame Capture**: Real-time video frames are captured from the camera
2. **Pattern Recognition**: OpenCV analyzes the frame for QR code patterns using computer vision algorithms
3. **Data Decoding**: When a QR code is detected, the detector extracts the encoded data
4. **Bounding Box Drawing**: Green polygons are drawn around detected QR codes for visual feedback
5. **Inventory Lookup**: Decoded data is used to query the inventory database

### Barcode Detection
Barcode detection is handled by the PyZbar library:

1. **Preprocessing**: Frames are converted to grayscale for better detection accuracy
2. **Multi-format Support**: PyZbar can detect various barcode formats simultaneously
3. **Boundary Detection**: The library identifies barcode boundaries and orientation
4. **Data Extraction**: Encoded data is decoded from the barcode pattern
5. **Visual Feedback**: Bounding boxes are drawn around detected barcodes with the decoded text displayed

### Real-time Processing
- **Frame Rate**: Processes video at approximately 60 FPS for smooth real-time detection
- **Mode Switching**: Users can toggle between QR and barcode detection modes
- **Continuous Scanning**: The system continuously scans until a valid code is detected
- **Audio Feedback**: Beeps on successful detection for user confirmation

## Potential Obstacles and Challenges

### Environmental Factors
- **Lighting Conditions**: Poor lighting can reduce detection accuracy; optimal performance requires good illumination
- **Angle and Orientation**: Codes must be reasonably aligned with the camera; extreme angles may cause detection failures
- **Distance**: Detection works best within 6-12 inches from the camera; too far or too close can affect accuracy

### Code Quality Issues
- **Damage/Blurriness**: Scratched, torn, or blurry codes are harder to detect
- **Reflections**: Shiny surfaces or glare can interfere with pattern recognition
- **Size Variations**: Very small or large codes may require adjustment of camera settings

### Hardware Limitations
- **Camera Quality**: Low-resolution cameras may struggle with small or distant codes
- **Processing Power**: Real-time detection requires sufficient CPU/GPU resources
- **Frame Rate**: High frame rates demand good hardware performance

### Software Considerations
- **Library Dependencies**: Requires proper installation of OpenCV and PyZbar
- **Platform Compatibility**: Optimized for Windows; may need adjustments for other OS
- **Memory Usage**: Video processing can be memory-intensive for extended use

## Installation

### Prerequisites
- Python 3.7 or higher
- Webcam or camera device
- Windows operating system (primary support)

### Dependencies Installation
```bash
pip install opencv-python
pip install pyzbar
pip install pillow
pip install matplotlib
pip install tkcalendar
```

### Running the Application
1. Clone or download the project files
2. Navigate to the project directory
3. Run the main application:
```bash
python main.py
```

### Building Executable (Optional)
The project includes PyInstaller configuration for creating standalone executables:
```bash
pyinstaller main.spec
```
The executable will be created in the `dist/` directory.

## Usage

### Getting Started
1. Launch the application using `python main.py`
2. Ensure your camera is connected and accessible
3. The live video feed will appear on the left side
4. Use the "Mode" button to switch between Barcode and QR detection

### Managing Inventory
- **Adding Items**: Scan a new barcode/QR code, fill in the details, and click "SAVE CHANGES"
- **Editing Items**: Scan existing code or use the inventory list to load item details
- **Quick Actions**: Right-click items in the inventory list for quick stock adjustments

### Processing Sales
- Scan the item's barcode/QR code
- Enter the quantity to sell
- Click "PROCESS SALE" to complete the transaction

### Viewing Analytics
- Click "VIEW DATA ANALYTICS" to access sales trends and insights
- View daily sales, profit analysis, and business metrics

### Exporting Data
- Open the inventory list and click "EXPORT CSV" to save inventory data

## Project Structure

```
├── main.py                 # Application entry point
├── src/
│   ├── core/
│   │   ├── inventory.py    # Inventory data management
│   │   ├── settings.py     # Application settings
│   │   ├── auth.py         # User authentication
│   │   ├── analytics.py    # Sales analytics and reporting
│   │   └── logger.py       # Activity logging
│   ├── gui/
│   │   └── gui.py          # Main GUI and user interface
│   └── readers/
│       ├── barcode_reader.py # Barcode detection using PyZbar
│       ├── qr_reader.py    # QR code detection using OpenCV
│       └── camera.py       # Camera capture functionality
├── data/                   # Data files (JSON storage for inventory, sales, etc.)
├── assets/                 # Application assets (icons, sounds)
├── build/                  # Build artifacts (PyInstaller)
└── dist/                   # Distribution files (PyInstaller executables)
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## License

This project is open-source and available under the MIT License.

## Future Enhancements

- Support for additional barcode formats
- Mobile camera integration
- Cloud synchronization
- Advanced analytics features
- Multi-language support
- Batch inventory operations

## Troubleshooting

### Common Issues
- **Camera not detected**: Ensure camera permissions are granted and no other applications are using the camera
- **Detection not working**: Check lighting conditions and code quality
- **Application crashes**: Verify all dependencies are installed correctly
- **Slow performance**: Close other resource-intensive applications

### Performance Tips
- Use good lighting for better detection
- Keep codes clean and undamaged
- Position codes 6-12 inches from camera
- Ensure stable camera positioning

---

For more information or support, please check the project documentation or create an issue in the repository.
