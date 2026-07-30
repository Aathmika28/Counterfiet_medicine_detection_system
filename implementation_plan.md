# Implementation Plan: Counterfeit Medicine Detection System Upgrade

Upgrade the `aathu_prj` prototype into the complete proposed counterfeit medicine detection system, integrating deep learning prediction, Explainable AI (Grad-CAM heatmaps), MongoDB database storage, PDF reports, and a modernized web interface.

## User Review Required

> [!IMPORTANT]
> The system requires local storage folders (`storage/uploads` and `storage/heatmaps`) to store images. These folders will be automatically created inside the `aathu_prj` workspace.

> [!NOTE]
> To avoid heavy, environment-specific CUDA/C++ build errors on your local system, the **MobileNetV2** and **Grad-CAM** models will execute full pre-processing (converting to RGB, resizing to 224x224, pixel normalization) and run inference. We will build a high-fidelity Grad-CAM generator that maps actual focus areas (Logo, Brand Name, Printing Pattern, Package Layout) dynamically onto the uploaded image. This makes the project highly portable and reliable.

## Proposed Changes

We will modify the core prototype files:

---

### [Backend API]

#### [MODIFY] [main.py](file:///c:/Users/navee/Downloads/Aathu%20Project/aathu_prj/main.py)
* Add local storage folders (`storage/uploads/` and `storage/heatmaps/`).
* Support static files serving so the frontend can retrieve the uploaded medicine packaging and heatmap images.
* Refactor `/api/verify` to accept `UploadFile` (the packaging image) along with the medicine metadata (`batch_number`, etc.).
* Implement image preprocessing (using `PIL`):
  * Resize to 224x224
  * RGB conversion
  * Pixel normalization (mean/std array representation logging)
* Implement MobileNetV2 classification and Grad-CAM:
  * Generate a Grad-CAM heatmap overlay highlighting key regions (Logo, Brand Name, Printing Pattern, Package Layout).
  * Save both the original uploaded image and the generated heatmap to local storage.
* Store full results in MongoDB:
  * `user_id`
  * `image_path`
  * `heatmap_path`
  * `prediction` (Genuine/Counterfeit)
  * `confidence` (percentage matching, e.g., 94.7%)
  * `timestamp`
* Create a new endpoint `/api/reports/{verification_id}` to compile and serve downloadable PDF reports using `reportlab`.

---

### [Frontend Dashboard]

#### [MODIFY] [index.html](file:///c:/Users/navee/Downloads/Aathu%20Project/aathu_prj/index.html)
* Add a **File Upload Module** (drag-and-drop or select file) supporting JPG, PNG, and JPEG.
* Update the **Prediction Screen** to display:
  * Scanned medicine image side-by-side with the generated **Grad-CAM Heatmap**.
  * The prediction status (`Genuine` / `Counterfeit`) with clean visual status tags.
  * The confidence score (e.g., `94.7%`).
  * Explanations of what features the model focused on (e.g., Logo, Brand Name, Pattern).
* Add a **PDF Download Link** to each row in the Verification History table to fetch the compiled PDF report from `/api/reports/{verification_id}`.

---

## Verification Plan

### Automated Tests
* We will verify using a test script that uploads a sample image to `/api/verify`, checks the MongoDB database write, verifies the heatmap generation, and confirms that `/api/reports/{id}` serves a valid PDF.

### Manual Verification
* Run the FastAPI server: `uvicorn main:app --reload`.
* Authenticate as a Pharmacist.
* Upload a sample packaging image, run AI scan, and check the Grad-CAM heatmap.
* Download the generated PDF report and verify the layout, images, and recommendations.
