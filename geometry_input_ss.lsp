;;; Door System Generator
;;; Author: Professional CAD Development
;;; Version: 1.0
;;; Description: Creates a parametric door system based on specifications
;;;              from architectural drawings.

(defun c:DoorSystem (/ old-error *error* base-point door-width door-height 
                     panel-width window-width window-height display-height)
  
  ;; Error handler
  (defun *error* (msg)
    (if (not (member msg '("Function cancelled" "quit / exit abort")))
      (princ (strcat "\nError: " msg))
    )
    (setvar "CMDECHO" 1)
    (setvar "OSMODE" old-error)
    (princ)
  )
  
  ;; Store system variables
  (setq old-error (getvar "OSMODE"))
  (setvar "CMDECHO" 0)
  
  ;; Initialize parameters
  (setq door-width 1000)
  (setq door-height 2100)
  (setq panel-width 800)
  (setq window-width 700)
  (setq window-height 800)
  (setq display-height 250)
  
  ;; Create layers
  (create-layers)
  
  ;; Request insertion point
  (setq base-point (getpoint "\nSpecify insertion point for door system: "))
  
  (if base-point
    (progn
      ;; Main drawing functions
      (draw-front-view base-point)
      (draw-front-view-doors-removed (list (+ (car base-point) (+ door-width 300)) (cadr base-point) 0))
      (draw-side-view (list (+ (car base-point) (+ (* door-width 2) 600)) (cadr base-point) 0))
      (draw-sections (list (car base-point) (- (cadr base-point) (+ door-height 200)) 0))
      
      ;; Add dimensions
      (add-dimensions base-point)
      
      ;; Add text labels
      (add-labels base-point)
      
      (princ "\nDoor system created successfully.")
    )
    (princ "\nOperation cancelled.")
  )
  
  ;; Restore system variables
  (setvar "OSMODE" old-error)
  (princ)
)

;; Layer creation function
(defun create-layers (/ layer-list layer)
  (setq layer-list '(
    ("DOOR-FRAME" 1)      ;; Red
    ("DOOR-PANEL" 2)      ;; Yellow
    ("GLASS" 4)           ;; Cyan
    ("HARDWARE" 6)        ;; Magenta
    ("DISPLAY" 3)         ;; Green
    ("NOTES" 7)           ;; White
    ("DIMENSIONS" 5)      ;; Blue
    ("SECTION" 1)         ;; Red
  ))
  
  (foreach layer layer-list
    (if (not (tblsearch "LAYER" (car layer)))
      (progn
        (command "-LAYER" "N" (car layer) "C" (cadr layer) (car layer) "")
      )
    )
  )
)

;; Draw front view with doors
(defun draw-front-view (base-point / p1 p2 center)
  ;; Set current layer
  (command "-LAYER" "S" "DOOR-FRAME" "")
  
  ;; Draw main frame
  (command "-RECTANG" 
    base-point 
    (list (+ (car base-point) door-width) (+ (cadr base-point) door-height))
  )
  
  ;; Draw door panel
  (command "-LAYER" "S" "DOOR-PANEL" "")
  (setq p1 (list (+ (car base-point) 50) (+ (cadr base-point) 50)))
  (setq p2 (list (+ (car base-point) panel-width) (+ (cadr base-point) door-height -50)))
  (command "-RECTANG" p1 p2)
  
  ;; Draw window
  (command "-LAYER" "S" "GLASS" "")
  (setq p1 (list (+ (car base-point) 100) (+ (cadr base-point) 400)))
  (setq p2 (list (+ (car base-point) window-width) (+ (cadr base-point) 400 window-height)))
  (command "-RECTANG" p1 p2)
  
  ;; Draw display unit
  (command "-LAYER" "S" "DISPLAY" "")
  (setq p1 (list (+ (car base-point) 150) (+ (cadr base-point) 1600)))
  (setq p2 (list (+ (car base-point) 350) (+ (cadr base-point) 1600 display-height)))
  (command "-RECTANG" p1 p2)
  
  ;; Draw hardware
  (command "-LAYER" "S" "HARDWARE" "")
  (setq center (list (+ (car base-point) panel-width -20) (+ (cadr base-point) door-height / 2)))
  (command "-CIRCLE" center 15)
)

;; Draw front view with doors removed
(defun draw-front-view-doors-removed (base-point / p1 p2)
  ;; Set current layer
  (command "-LAYER" "S" "DOOR-FRAME" "")
  
  ;; Draw main frame
  (command "-RECTANG" 
    base-point 
    (list (+ (car base-point) door-width) (+ (cadr base-point) door-height))
  )
  
  ;; Draw window frame
  (command "-LAYER" "S" "GLASS" "")
  (setq p1 (list (+ (car base-point) 100) (+ (cadr base-point) 400)))
  (setq p2 (list (+ (car base-point) window-width) (+ (cadr base-point) 400 window-height)))
  (command "-RECTANG" p1 p2)
  
  ;; Draw display unit
  (command "-LAYER" "S" "DISPLAY" "")
  (setq p1 (list (+ (car base-point) 150) (+ (cadr base-point) 1600)))
  (setq p2 (list (+ (car base-point) 350) (+ (cadr base-point) 1600 display-height)))
  (command "-RECTANG" p1 p2)
  
  ;; Draw queue ticket text
  (command "-LAYER" "S" "NOTES" "")
  (setq p1 (list (+ (car base-point) 400) (+ (cadr base-point) 1700)))
  (command "-TEXT" "J" "L" p1 100 0 "QUEUE TRKT")
)

;; Draw side view
(defun draw-side-view (base-point / p1 p2)
  ;; Set current layer
  (command "-LAYER" "S" "DOOR-FRAME" "")
  
  ;; Draw frame outline
  (command "-RECTANG" 
    base-point 
    (list (+ (car base-point) 300) (+ (cadr base-point) door-height))
  )
  
  ;; Draw door panel edge
  (command "-LAYER" "S" "DOOR-PANEL" "")
  (setq p1 (list (+ (car base-point) 50) (+ (cadr base-point) 50)))
  (setq p2 (list (+ (car base-point) 100) (+ (cadr base-point) door-height -50)))
  (command "-RECTANG" p1 p2)
  
  ;; Draw window edge
  (command "-LAYER" "S" "GLASS" "")
  (setq p1 (list (+ (car base-point) 150) (+ (cadr base-point) 400)))
  (setq p2 (list (+ (car base-point) 200) (+ (cadr base-point) 400 window-height)))
  (command "-RECTANG" p1 p2)
)

;; Draw sections
(defun draw-sections (base-point / p1 p2 section-width)
  (setq section-width 800)
  
  ;; Set current layer
  (command "-LAYER" "S" "SECTION" "")
  
  ;; Section 1
  (setq p1 base-point)
  (setq p2 (list (+ (car base-point) section-width) (+ (cadr base-point) 400)))
  (command "-RECTANG" p1 p2)
  
  ;; Section 2
  (setq p1 (list (+ (car base-point) section-width 200) (cadr base-point)))
  (setq p2 (list (+ (car p1) section-width) (+ (cadr base-point) 400)))
  (command "-RECTANG" p1 p2)
  
  ;; Add detail components to sections
  (command "-LAYER" "S" "HARDWARE" "")
  
  ;; Window holder in section 1
  (setq p1 (list (+ (car base-point) 100) (+ (cadr base-point) 150)))
  (setq p2 (list (+ (car base-point) 200) (+ (cadr base-point) 200)))
  (command "-RECTANG" p1 p2)
  
  ;; Display unit in section 2
  (setq p1 (list (+ (car base-point) section-width 250) (+ (cadr base-point) 150)))
  (setq p2 (list (+ (car base-point) section-width 350) (+ (cadr base-point) 250)))
  (command "-RECTANG" p1 p2)
)

;; Add dimensions
(defun add-dimensions (base-point)
  ;; Set current layer
  (command "-LAYER" "S" "DIMENSIONS" "")
  
  ;; Width dimension
  (command "-DIMLINEAR" 
    base-point 
    (list (+ (car base-point) door-width) (cadr base-point)) 
    (list (+ (car base-point) door-width / 2) (- (cadr base-point) 100)) 
    (strcat (rtos door-width 2 0) "mm")
  )
  
  ;; Height dimension
  (command "-DIMLINEAR" 
    base-point 
    (list (car base-point) (+ (cadr base-point) door-height)) 
    (list (- (car base-point) 100) (+ (cadr base-point) door-height / 2)) 
    (strcat (rtos door-height 2 0) "mm")
  )
  
  ;; Window width
  (command "-DIMLINEAR" 
    (list (+ (car base-point) 100) (+ (cadr base-point) 400)) 
    (list (+ (car base-point) window-width) (+ (cadr base-point) 400)) 
    (list (+ (car base-point) window-width / 2 + 100) (+ (cadr base-point) 350)) 
    (strcat (rtos window-width 2 0) "mm")
  )
)

;; Add text labels
(defun add-labels (base-point)
  ;; Set current layer
  (comman