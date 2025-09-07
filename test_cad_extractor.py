import cv2
import numpy as np
import json
import base64
import anthropic
import os
import sys
from pathlib import Path
from typing import Dict, List, Any
import time

from dotenv import load_dotenv
load_dotenv()  # <--- NEW

class CADGeometryExtractor:
    def __init__(self, image_path: str, api_key: str = None):
        self.image_path = image_path
        self.image = None
        self.api_key = api_key or os.getenv('ANTHROPIC_API_KEY')
        self.client = None
        self.results = {}
        
        # Initialize Anthropic client
        if self.api_key:
            self.client = anthropic.Anthropic(api_key=self.api_key)
        else:
            print("No API key found. Set ANTHROPIC_API_KEY environment variable")
            
    def check_requirements(self):
        """Check if all requirements are met"""
        print("🔍 Checking requirements...")
        
        # Check if image exists
        if not os.path.exists(self.image_path):
            print(f" Image file not found: {self.image_path}")
            return False
            
        # Check API key
        if not self.api_key:
            print("API key not found. Please set ANTHROPIC_API_KEY environment variable")
            return False
            
        # Check if image can be loaded
        test_image = cv2.imread(self.image_path)
        if test_image is None:
            print(f"❌ Cannot load image: {self.image_path}")
            print("   Supported formats: PNG, JPG, JPEG, BMP, TIFF")
            return False
            
        print("✅ All requirements met!")
        return True
    
    def encode_image_to_base64(self) -> str:
        """Convert image to base64 for Claude API"""
        try:
            with open(self.image_path, "rb") as image_file:
                return base64.b64encode(image_file.read()).decode('utf-8')
        except Exception as e:
            print(f"❌ Error encoding image: {e}")
            return None
    
    def test_api_connection(self):
        """Test if API connection works"""
        print("🔌 Testing API connection...")
        try:
            response = self.client.messages.create(
                model="claude-3-7-sonnet-latest",
                max_tokens=50,
                messages=[
                    {
                        "role": "user",
                        "content": "Hello! Can you respond with just 'API connection successful'?"
                    }
                ]
            )
            print("✅ API connection successful!")
            return True
        except Exception as e:
            print(f"❌ API connection failed: {e}")
            return False
    
    def extract_basic_geometry(self):
        """Basic computer vision extraction"""
        print("📐 Extracting basic geometry with computer vision...")
        
        # Load and preprocess image
        self.image = cv2.imread(self.image_path)
        gray = cv2.cvtColor(self.image, cv2.COLOR_BGR2GRAY)
        
        # Edge detection
        edges = cv2.Canny(gray, 50, 150, apertureSize=3)
        
        # Find rectangles
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        rectangles = []
        for contour in contours:
            epsilon = 0.02 * cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, epsilon, True)
            
            if len(approx) == 4:
                x, y, w, h = cv2.boundingRect(approx)
                if w > 50 and h > 50:  # Filter small rectangles
                    rectangles.append({
                        'x': int(x), 'y': int(y), 
                        'width': int(w), 'height': int(h),
                        'area': int(w * h)
                    })
        
        # Find lines
        lines = cv2.HoughLinesP(edges, 1, np.pi/180, threshold=100, 
                               minLineLength=50, maxLineGap=10)
        
        line_segments = []
        if lines is not None:
            for line in lines[:20]:  # Top 20 lines
                x1, y1, x2, y2 = line[0]
                length = np.sqrt((x2-x1)**2 + (y2-y1)**2)
                line_segments.append({
                    'start': [int(x1), int(y1)],
                    'end': [int(x2), int(y2)],
                    'length': float(length)
                })
        
        self.results['basic_extraction'] = {
            'image_size': {'width': self.image.shape[1], 'height': self.image.shape[0]},
            'rectangles': sorted(rectangles, key=lambda r: r['area'], reverse=True)[:10],
            'lines': sorted(line_segments, key=lambda l: l['length'], reverse=True)[:15]
        }
        
        print(f"✅ Found {len(rectangles)} rectangles, {len(line_segments)} lines")
        return True
    
    def analyze_with_claude(self):
        """Advanced analysis with Claude Vision"""
        print("🧠 Analyzing with Claude Vision (this may take 30-60 seconds)...")
        
        image_base64 = self.encode_image_to_base64()
        if not image_base64:
            return False
        
        prompt = """
Analyze this CAD/technical drawing and extract detailed geometry information.

Please provide:

1. **MAIN ELEMENTS**: Identify key architectural/engineering elements
   - Door panels, frames, windows, structural elements
   - Approximate coordinates and dimensions

2. **DIMENSIONS**: Extract visible measurements
   - Read dimension values and labels
   - Identify what each dimension measures

3. **GEOMETRY**: Precise geometric elements
   - Rectangles, lines, arcs, circles
   - Coordinate locations and sizes

4. **TEXT/LABELS**: All visible text
   - Dimensions, labels, notes, specifications

5. **DRAWING VIEWS**: Different views/projections
   - Front view, side view, section views
   - Scale and orientation

Return your analysis as structured text that can be converted to CAD geometry.
Focus on extracting precise, usable coordinate and dimension data.
"""

        try:
            start_time = time.time()
            
            response = self.client.messages.create(
                model="claude-3-7-sonnet-latest",  # Best model for vision
                max_tokens=4000,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": "image/jpeg",
                                    "data": image_base64
                                }
                            },
                            {
                                "type": "text",
                                "text": prompt
                            }
                        ]
                    }
                ]
            )
            
            analysis_time = time.time() - start_time
            analysis_text = response.content[0].text
            
            self.results['claude_analysis'] = {
                'analysis': analysis_text,
                'processing_time': f"{analysis_time:.1f} seconds",
                'tokens_used': len(analysis_text.split()) * 1.3  # Rough estimate
            }
            
            print(f"✅ Claude analysis completed in {analysis_time:.1f} seconds")
            return True
            
        except Exception as e:
            print(f"❌ Claude analysis failed: {e}")
            return False
    
    def generate_autolisp_code(self):
        """Generate AutoLISP code from analysis"""
        if 'claude_analysis' not in self.results:
            print("⚠️  No Claude analysis found, using basic extraction")
            return self.generate_basic_autolisp()
        
        print("🛠️  Generating AutoLISP code with Claude...")
        
        analysis = self.results['claude_analysis']['analysis']
        basic_data = self.results.get('basic_extraction', {})
        
        prompt = f"""
Generate professional AutoLISP code based on this CAD analysis and geometry data:

CLAUDE ANALYSIS:
{analysis}

BASIC GEOMETRY DATA:
{json.dumps(basic_data, indent=2)}

Create AutoLISP code that:

1. **RECREATES THE GEOMETRY**: Draw the main elements accurately
2. **USES PROPER LAYERS**: Create appropriate layers for different elements
3. **INCLUDES DIMENSIONS**: Add dimension annotations where identified
4. **IS WELL-STRUCTURED**: Professional, commented code
5. **IS READY TO USE**: Can be loaded directly in AutoCAD

Generate complete, working AutoLISP code with:
- Main loading function
- Layer creation
- Geometry drawing commands
- Error handling
- User feedback

Make it production-ready and well-documented.
"""

        try:
            response = self.client.messages.create(
                model="claude-3-7-sonnet-latest",
                max_tokens=3000,
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ]
            )
            
            lsp_code = response.content[0].text
            
            # Clean up the code (remove markdown formatting if present)
            if "```lisp" in lsp_code:
                lsp_code = lsp_code.split("```lisp")[1].split("```")[0]
            elif "```" in lsp_code:
                lsp_code = lsp_code.split("```")[1].split("```")[0]
            
            self.results['autolisp_code'] = lsp_code.strip()
            
            print("✅ AutoLISP code generated")
            return True
            
        except Exception as e:
            print(f"❌ AutoLISP generation failed: {e}")
            return False
    
    def generate_basic_autolisp(self):
        """Generate basic AutoLISP from computer vision only"""
        print("🛠️  Generating basic AutoLISP code...")
        
        basic_data = self.results.get('basic_extraction', {})
        rectangles = basic_data.get('rectangles', [])
        lines = basic_data.get('lines', [])
        
        lsp_code = """;; Auto-generated AutoLISP from CAD Geometry Extractor
;; Basic extraction - computer vision only

(defun c:load-extracted-geometry ()
  (princ "\\nLoading extracted geometry...")
  
  ;; Create layers
  (command "LAYER" "M" "CAD-RECTANGLES" "C" "2" "" "")
  (command "LAYER" "M" "CAD-LINES" "C" "1" "" "")
  
  ;; Draw rectangles as polylines
  (setq layer-current (getvar "CLAYER"))
  (setvar "CLAYER" "CAD-RECTANGLES")
  
"""
        
        # Add rectangles
        for i, rect in enumerate(rectangles[:10]):
            x, y, w, h = rect['x'], rect['y'], rect['width'], rect['height']
            lsp_code += f"""  ;; Rectangle {i+1} - Area: {rect['area']}
  (command "PLINE" 
           (list {x} {y}) 
           (list {x+w} {y}) 
           (list {x+w} {y+h}) 
           (list {x} {y+h}) 
           "C")
"""
        
        # Add major lines
        lsp_code += f"""
  ;; Draw major lines
  (setvar "CLAYER" "CAD-LINES")
"""
        
        for i, line in enumerate(lines[:10]):
            x1, y1 = line['start']
            x2, y2 = line['end']
            lsp_code += f"""  (command "LINE" (list {x1} {y1}) (list {x2} {y2}) "")
"""
        
        lsp_code += """
  ;; Restore layer
  (setvar "CLAYER" layer-current)
  
  (princ "\\nGeometry loaded successfully!")
  (princ "\\nFound """ + str(len(rectangles)) + """ rectangles and """ + str(len(lines)) + """ lines")
  (princ)
)

;; Auto-execute
(c:load-extracted-geometry)
"""
        
        self.results['autolisp_code'] = lsp_code
        print("✅ Basic AutoLISP code generated")
        return True
    
    def save_results(self):
        """Save all results to files"""
        print("💾 Saving results...")
        
        base_name = Path(self.image_path).stem
        
        # Save Claude analysis
        if 'claude_analysis' in self.results:
            with open(f"analysis_{base_name}.txt", 'w', encoding='utf-8') as f:
                f.write(self.results['claude_analysis']['analysis'])
            print(f"✅ Analysis saved: analysis_{base_name}.txt")
        
        # Save AutoLISP code
        if 'autolisp_code' in self.results:
            with open(f"geometry_{base_name}.lsp", 'w', encoding='utf-8') as f:
                f.write(self.results['autolisp_code'])
            print(f"✅ AutoLISP saved: geometry_{base_name}.lsp")
        
        # Save basic geometry data
        if 'basic_extraction' in self.results:
            with open(f"geometry_data_{base_name}.json", 'w', encoding='utf-8') as f:
                json.dump(self.results['basic_extraction'], f, indent=2)
            print(f"✅ Geometry data saved: geometry_data_{base_name}.json")
        
        # Create summary report
        summary = f"""# CAD Geometry Extraction Report

## Source Image
File: {self.image_path}
Processed: {time.strftime('%Y-%m-%d %H:%M:%S')}

## Results Summary
"""
        
        if 'basic_extraction' in self.results:
            basic = self.results['basic_extraction']
            summary += f"""
### Basic Extraction (Computer Vision)
- Image Size: {basic['image_size']['width']} x {basic['image_size']['height']} pixels
- Rectangles Found: {len(basic['rectangles'])}
- Lines Found: {len(basic['lines'])}
"""
        
        if 'claude_analysis' in self.results:
            claude = self.results['claude_analysis']
            summary += f"""
### Claude Analysis (AI Vision)
- Processing Time: {claude['processing_time']}
- Estimated Tokens Used: ~{claude.get('tokens_used', 'Unknown')}
- Advanced Analysis: ✅ Completed
"""
        
        summary += f"""
## Generated Files
- `analysis_{base_name}.txt` - Detailed AI analysis
- `geometry_{base_name}.lsp` - AutoLISP file for AutoCAD
- `geometry_data_{base_name}.json` - Raw geometry data
- `report_{base_name}.md` - This summary report

## Usage
1. Load LSP file in AutoCAD: (load "geometry_{base_name}.lsp")
2. Run the geometry loading function
3. Check layers: CAD-RECTANGLES, CAD-LINES

## Cost Estimate
Estimated API cost for this extraction: $0.30 - $0.80 USD
"""
        
        with open(f"report_{base_name}.md", 'w', encoding='utf-8') as f:
            f.write(summary)
        print(f"✅ Report saved: report_{base_name}.md")
    
    def create_visualization(self):
        """Create visual output showing detected geometry"""
        if self.image is None:
            return
        
        print("🎨 Creating visualization...")
        
        vis_image = self.image.copy()
        basic_data = self.results.get('basic_extraction', {})
        
        # Draw rectangles in green
        for rect in basic_data.get('rectangles', []):
            x, y, w, h = rect['x'], rect['y'], rect['width'], rect['height']
            cv2.rectangle(vis_image, (x, y), (x+w, y+h), (0, 255, 0), 3)
            cv2.putText(vis_image, f"A:{rect['area']}", (x, y-10), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        
        # Draw lines in blue
        for line in basic_data.get('lines', []):
            x1, y1 = line['start']
            x2, y2 = line['end']
            cv2.line(vis_image, (x1, y1), (x2, y2), (255, 0, 0), 2)
        
        base_name = Path(self.image_path).stem
        output_path = f"visualization_{base_name}.jpg"
        cv2.imwrite(output_path, vis_image)
        print(f"✅ Visualization saved: {output_path}")
    
    def run_complete_extraction(self):
        """Run the complete extraction process"""
        print("🚀 Starting Complete CAD Geometry Extraction")
        print("=" * 60)
        
        # Check requirements
        if not self.check_requirements():
            return False
        
        # Test API if available
        if self.client:
            if not self.test_api_connection():
                print("⚠️  Continuing with basic extraction only...")
        
        # Extract basic geometry
        if not self.extract_basic_geometry():
            print("❌ Basic extraction failed")
            return False
        
        # Try Claude analysis if API is available
        if self.client:
            self.analyze_with_claude()
        else:
            print("⚠️  No API key - skipping Claude analysis")
        
        # Generate AutoLISP code
        if not self.generate_autolisp_code():
            print("❌ AutoLISP generation failed")
            return False
        
        # Save results
        self.save_results()
        
        # Create visualization
        self.create_visualization()
        
        # Print summary
        self.print_summary()
        
        return True
    
    def print_summary(self):
        """Print final summary"""
        print("\n" + "=" * 60)
        print("🎉 EXTRACTION COMPLETED SUCCESSFULLY!")
        print("=" * 60)
        
        basic = self.results.get('basic_extraction', {})
        if basic:
            print(f"📊 Geometry Found:")
            print(f"   • Rectangles: {len(basic.get('rectangles', []))}")
            print(f"   • Lines: {len(basic.get('lines', []))}")
        
        if 'claude_analysis' in self.results:
            claude = self.results['claude_analysis']
            print(f"🧠 AI Analysis: ✅ Completed in {claude.get('processing_time', 'Unknown')}")
            print(f"💰 Estimated Cost: ~$0.30-0.80 USD")
        else:
            print("🧠 AI Analysis: ⚠️ Skipped (no API key)")
            print("💰 Cost: $0.00 (basic extraction only)")
        
        print(f"\n📁 Files Generated:")
        base_name = Path(self.image_path).stem
        print(f"   • geometry_{base_name}.lsp (AutoLISP file)")
        print(f"   • analysis_{base_name}.txt (AI analysis)")
        print(f"   • geometry_data_{base_name}.json (raw data)")
        print(f"   • visualization_{base_name}.jpg (visual result)")
        print(f"   • report_{base_name}.md (summary report)")
        
        print(f"\n🎯 Next Steps:")
        print(f"   1. Load LSP file in AutoCAD: (load \"geometry_{base_name}.lsp\")")
        print(f"   2. Check the visualization to see what was detected")
        print(f"   3. Review the analysis file for detailed insights")
        
        print("=" * 60)


def main():
    """Main function to run the extractor"""
    print("🎯 CAD Geometry Extractor - Complete Test")
    print("Ready to process your DWG/CAD images!")
    print("=" * 50)
    
    # Configuration - Update these paths
    IMAGE_PATH = "input_ss.jpg"  # ← CHANGE THIS to your image file
    API_KEY = None  # Will use ANTHROPIC_API_KEY environment variable
    
    # Alternative: specify API key directly (less secure)
    # API_KEY = "sk-ant-api-your-key-here"
    
    # Check if image path needs to be updated
    if IMAGE_PATH == "input_ss.jpg":
        print("⚠️  Please update IMAGE_PATH to point to your actual CAD image file")
        print("   Supported formats: PNG, JPG, JPEG, BMP, TIFF")
        print("   Example: IMAGE_PATH = 'my_door_drawing.jpg'")
        
        # Try to find common CAD image files in current directory
        common_extensions = ['.jpg', '.jpg', '.jpeg', '.bmp', '.tiff']
        current_dir = Path('.')
        cad_files = []
        
        for ext in common_extensions:
            cad_files.extend(list(current_dir.glob(f"*{ext}")))
            cad_files.extend(list(current_dir.glob(f"*{ext.upper()}")))
        
        if cad_files:
            print(f"\n📁 Found image files in current directory:")
            for i, file in enumerate(cad_files[:5]):  # Show first 5
                print(f"   {i+1}. {file.name}")
            
            try:
                choice = input(f"\nSelect file (1-{min(5, len(cad_files))}) or press Enter to skip: ")
                if choice and choice.isdigit() and 1 <= int(choice) <= len(cad_files):
                    IMAGE_PATH = str(cad_files[int(choice)-1])
                    print(f"✅ Selected: {IMAGE_PATH}")
            except (KeyboardInterrupt, EOFError):
                print("\nExiting...")
                return
        
        if IMAGE_PATH == "input_ss.jpg" and not os.path.exists(IMAGE_PATH):
            print("\n❌ No 'input_ss.jpg' file found. Please save your CAD image with this exact name.")
            return
    
    # Create and run extractor
    try:
        extractor = CADGeometryExtractor(IMAGE_PATH, API_KEY)
        success = extractor.run_complete_extraction()
        
        if success:
            print("\n✨ Extraction completed successfully!")
        else:
            print("\n❌ Extraction failed. Check the error messages above.")
            
    except KeyboardInterrupt:
        print("\n\n🛑 Extraction cancelled by user")
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        print("Please check your image file and API key")


if __name__ == "__main__":
    main()
