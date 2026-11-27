
import cv2
import numpy as np
import requests
import torch

from PIL import Image
from io import BytesIO

from transformers import (
    CLIPProcessor,
    CLIPModel,
    BlipProcessor,
    BlipForConditionalGeneration
)


# ==================================================
# DEVICE CONFIGURATION
# ==================================================

device = "cuda" if torch.cuda.is_available() else "cpu"

print("Computer vision device:", device)


# ==================================================
# CLIP MODEL
# ==================================================

model_name = "openai/clip-vit-base-patch32"

model = CLIPModel.from_pretrained(model_name).to(device)
processor = CLIPProcessor.from_pretrained(model_name)

model.eval()

print("CLIP model loaded successfully:", device)


# ==================================================
# BLIP MODEL - LAZY LOADING
# ==================================================

blip_processor = None
blip_model = None


def identify_product_from_image(pil_img):

    global blip_processor, blip_model

    try:

        if blip_processor is None or blip_model is None:

            print("Loading BLIP product identification model...")

            blip_name = "Salesforce/blip-image-captioning-base"

            blip_processor = BlipProcessor.from_pretrained(
                blip_name
            )

            blip_model = BlipForConditionalGeneration.from_pretrained(
                blip_name
            ).to(device)

            blip_model.eval()

            print("BLIP model loaded successfully!")

        inputs = blip_processor(
            images=pil_img,
            return_tensors="pt"
        ).to(device)

        with torch.no_grad():

            output = blip_model.generate(
                **inputs,
                max_new_tokens=40
            )

        caption = blip_processor.decode(
            output[0],
            skip_special_tokens=True
        ).strip()

        print("Identified product:", caption)

        return {
            "identified_product": caption,
            "search_query": caption
        }

    except Exception as e:

        print("Product identification error:", e)

        return {
            "identified_product": "",
            "search_query": "",
            "identification_error": str(e)
        }


# ==================================================
# IMAGE PREPARATION
# ==================================================

def prepare_image(pil_img):

    pil_img = pil_img.convert("RGB")

    open_cv_image = cv2.cvtColor(
        np.array(pil_img),
        cv2.COLOR_RGB2BGR
    )

    return pil_img, open_cv_image


# ==================================================
# DOWNLOAD IMAGE FROM URL
# ==================================================

def download_image(url: str):

    headers = {
        "User-Agent": "Mozilla/5.0",
        "Referer": "https://www.flipkart.com/"
    }

    response = requests.get(
        url,
        headers=headers,
        timeout=15
    )

    response.raise_for_status()

    pil_img = Image.open(
        BytesIO(response.content)
    )

    return prepare_image(pil_img)


# ==================================================
# UPLOADED IMAGE ANALYSIS
# ==================================================

def analyze_uploaded_image(
    image_bytes: bytes,
    product_title: str = None
) -> dict:

    try:

        pil_img = Image.open(
            BytesIO(image_bytes)
        )

        pil_img, cv_img = prepare_image(pil_img)

        results = analyze_image(
            pil_img,
            cv_img,
            product_title
        )

        identification = identify_product_from_image(
            pil_img
        )

        results.update(identification)

        return results

    except Exception as e:

        print("Uploaded image analysis error:", e)

        return {
            "error": f"Could not process uploaded image: {str(e)}"
        }


# ==================================================
# IMAGE URL ANALYSIS
# ==================================================

def analyze_image_quality(
    image_url: str,
    product_title: str = None
) -> dict:

    try:

        pil_img, cv_img = download_image(image_url)

        return analyze_image(
            pil_img,
            cv_img,
            product_title
        )

    except Exception as e:

        print("Image URL analysis error:", e)

        return {
            "error": f"Problem loading image: {str(e)}"
        }


# ==================================================
# SHARED IMAGE QUALITY ANALYSIS
# ==================================================

def analyze_image(
    pil_img,
    cv_img,
    product_title=None
) -> dict:

    height, width, _ = cv_img.shape

    # ----------------------------------------------
    # 1. RESOLUTION SCORE
    # ----------------------------------------------

    resolution_score = 100

    if width < 500 or height < 500:
        resolution_score = 60

    if width < 300 or height < 300:
        resolution_score = 30

    # ----------------------------------------------
    # 2. SHARPNESS ANALYSIS
    # ----------------------------------------------

    gray = cv2.cvtColor(
        cv_img,
        cv2.COLOR_BGR2GRAY
    )

    laplacian_var = cv2.Laplacian(
        gray,
        cv2.CV_64F
    ).var()

    sharpness_score = min(
        100,
        round((laplacian_var / 500) * 100, 2)
    )

    # ----------------------------------------------
    # 3. CLIP AESTHETIC ANALYSIS
    # ----------------------------------------------

    aesthetic_prompts = [

        "a high quality, sharp, well lit professional e-commerce product photograph with clear details",

        "a blurry, dark, low quality, out of focus or messy photograph"

    ]

    inputs_aes = processor(
        text=aesthetic_prompts,
        images=pil_img,
        return_tensors="pt",
        padding=True
    ).to(device)

    with torch.no_grad():

        outputs_aes = model(**inputs_aes)

    probs_aes = outputs_aes.logits_per_image.softmax(
        dim=1
    )

    clip_aesthetic_score = round(
        probs_aes[0][0].item() * 100,
        2
    )

    # ----------------------------------------------
    # 4. PRODUCT TITLE CONSISTENCY
    # ----------------------------------------------

    consistency_score = None
    consistency_status = "Not evaluated"

    if product_title and product_title.strip():

        short_title = product_title.strip()[:60]

        match_prompts = [

            f"a photograph of {short_title}",

            "a photograph of a completely different unrelated object"

        ]

        inputs_match = processor(
            text=match_prompts,
            images=pil_img,
            return_tensors="pt",
            padding=True
        ).to(device)

        with torch.no_grad():

            outputs_match = model(**inputs_match)

        probs_match = outputs_match.logits_per_image.softmax(
            dim=1
        )

        consistency_score = round(
            probs_match[0][0].item() * 100,
            2
        )

        if consistency_score < 40:

            consistency_status = "Potential mismatch"

        elif consistency_score < 60:

            consistency_status = "Needs manual review"

        else:

            consistency_status = "Possible match"

    # ----------------------------------------------
    # 5. OVERALL IMAGE QUALITY
    # ----------------------------------------------

    overall_score = round(

        (resolution_score * 0.2)

        + (sharpness_score * 0.2)

        + (clip_aesthetic_score * 0.6)

    )

    if overall_score >= 75:
        status = "Good"

    elif overall_score >= 50:
        status = "Average"

    else:
        status = "Poor"

    # ----------------------------------------------
    # 6. RESPONSE
    # ----------------------------------------------

    return {

        "width": int(width),

        "height": int(height),

        "blur_metric": round(
            float(laplacian_var),
            2
        ),

        "resolution_score": resolution_score,

        "physical_score": resolution_score,

        "sharpness_score": sharpness_score,

        "clip_aesthetic_score": clip_aesthetic_score,

        "consistency_score": consistency_score,

        "consistency_status": consistency_status,

        "overall_score": overall_score,

        "status": status,

        "analysis_status": "success"

    }
