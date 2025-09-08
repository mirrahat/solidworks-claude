;;; cabinet-enclosure.lsp
;;; Cabinet and Enclosure Technical Drawing Generator
;;; Recreates cabinet panel layouts with doors and equipment configurations
;;; Created based on analyzed drawing data
;;; Version 1.0

(defun c:CabinetLayout (/ *error* ss pt1 pt2 dims)
  ;; Error handler function
  (defun *error* (msg)
    (if (not (wcmatch (strcase msg) "*BREAK,*CANCEL*,*EXIT*"))
      (princ (strcat "\nError: " msg))
    )
    (setvar "CMDECHO" cmde)
    (setvar "OSMODE" osm)
    (setvar "ORTHOMODE" orth)
    (princ)
  )
  
  ;; Save current settings
  (setq cmde (getvar "CMDECHO"))
  (setq osm (getvar "OSMODE"))
  (setq orth (getvar "ORTHOMODE"))
  
  ;; Configure environment
  (setvar "CMDECHO" 0)
  (setvar "OSMODE" 0)
  (setvar "ORTHOMODE" 1)
  
  ;; Create layers
  (create-cabinet-layers)
  
  ;; Get insertion point
  (setq pt1 (getpoint "\nSelect insertion point for cabinet layout: "))
  (if (null pt1)
    (setq pt1 (list 0 0 0))
  )
  
  ;; Define dimensions based on analysis
  (setq dims (list
              (cons 'panel_width_left 1000)
              (cons 'panel_width_middle 700)
              (cons 'panel_width_right 800)
              (cons 'panel_height 1400)
              (cons 'panel_depth 500)
            ))
  
  ;; Draw cabinet layout
  (draw-cabinet-layout pt1 dims)
  
  ;; Restore settings
  (setvar "CMDECHO" cmde)
  (setvar "OSMODE" osm)
  (setvar "ORTHOMODE" orth)
  
  (princ "\nCabinet layout complete!")
  (princ)
)

(defun create-cabinet-layers ( / layers)
  ;; Create necessary layers with appropriate colors
  (setq layers
    '(
      ("C-DOOR-FRAME" 1)        ;; Red
      ("C-DOOR-PANEL" 7)        ;; White
      ("C-ENCLOSURE" 4)         ;; Cyan
      ("C-EQUIPMENT" 3)         ;; Green
      ("C-GUIDE-TRAY" 6)        ;; Magenta
      ("C-SECTION" 2)           ;; Yellow
      ("C-DIMENSION" 3)         ;; Green
      ("C-TEXT" 7)              ;; White
      ("C-HIDDEN" 5)            ;; Blue
     )
  )
  
  ;; Create each layer if it doesn't exist
  (foreach layer layers
    (if (null (tblsearch "LAYER" (car layer)))
      (progn
        (command "_LAYER" "_N" (car layer) "_C" (cadr layer) (car layer) "")
      )
    )
  )
)

(defun draw-cabinet-layout (origin dims / width1 width2 width3 height depth
                           curr-x curr-y door-offset panel-x panel-y)
  ;; Extract dimensions
  (setq width1 (cdr (assoc 'panel_width_left dims)))
  (setq width2 (cdr (assoc 'panel_width_middle dims)))
  (setq width3 (cdr (assoc 'panel_width_right dims)))
  (setq height (cdr (assoc 'panel_height dims)))
  (setq depth (cdr (assoc 'panel_depth dims)))
  
  ;; Set initial coordinates
  (setq curr-x (car origin))
  (setq curr-y (cadr origin))
  (setq door-offset 40)  ;; Offset for door panels
  
  ;; Draw left panel (1000mm) - "FRONT VIEW WITH DOORS SHOWN"
  (setlayer "C-ENCLOSURE")
  (setq panel-x curr-x)
  (setq panel-y curr-y)
  (command "_RECTANGLE" 
           (list panel-x panel-y 0) 
           (list (+ panel-x width1) (+ panel-y height) 0))
  
  ;; Draw door frames
  (setlayer "C-DOOR-FRAME")
  ;; Upper door
  (command "_RECTANGLE" 
           (list (+ panel-x door-offset) (+ panel-y (/ height 2) 20) 0) 
           (list (+ panel-x width1 (- door-offset)) (+ panel-y height (- door-offset)) 0))
  ;; Lower door
  (command "_RECTANGLE" 
           (list (+ panel-x door-offset) (+ panel-y door-offset) 0) 
           (list (+ panel-x width1 (- door-offset)) (+ panel-y (/ height 2) (- 20)) 0))
  
  ;; Draw door swing indicators
  (command "_LINE" 
           (list (+ panel-x door-offset) (+ panel-y (/ height 2) 20) 0)
           (list (+ panel-x door-offset 80) (+ panel-y (/ height 2) 100) 0)
           "")
  (command "_LINE" 
           (list (+ panel-x door-offset) (+ panel-y (/ height 2) (- 20)) 0)
           (list (+ panel-x door-offset 80) (+ panel-y (/ height 2) (- 100)) 0)
           "")
  
  ;; Add "FRONT VIEW WITH DOORS SHOWN" label
  (setlayer "C-TEXT")
  (command "_TEXT" "J" "MC" 
           (list (+ panel-x (/ width1 2)) (+ panel-y height 50) 0) 
           30 0 "FRONT VIEW WITH DOORS SHOWN")
  
  ;; Update current x position for next panel
  (setq curr-x (+ curr-x width1 100))
  
  ;; Draw middle panel (700mm) - "FRONT VIEW WITH ENCLOSURE DOORS SHOWN"
  (setlayer "C-ENCLOSURE")
  (setq panel-x curr-x)
  (setq panel-y curr-y)
  (command "_RECTANGLE" 
           (list panel-x panel-y 0) 
           (list (+ panel-x width2) (+ panel-y height) 0))
  
  ;; Draw enclosure doors
  (setlayer "C-DOOR-PANEL")
  ;; Upper enclosure doors
  (command "_RECTANGLE" 
           (list (+ panel-x door-offset) (+ panel-y (/ height 2) 20) 0) 
           (list (+ panel-x (/ width2 2) (- 10)) (+ panel-y height (- door-offset)) 0))
  (command "_RECTANGLE" 
           (list (+ panel-x (/ width2 2) 10) (+ panel-y (/ height 2) 20) 0) 
           (list (+ panel-x width2 (- door-offset)) (+ panel-y height (- door-offset)) 0))
  
  ;; Lower enclosure doors
  (command "_RECTANGLE" 
           (list (+ panel-x door-offset) (+ panel-y door-offset) 0) 
           (list (+ panel-x (/ width2 2) (- 10)) (+ panel-y (/ height 2) (- 20)) 0))
  (command "_RECTANGLE" 
           (list (+ panel-x (/ width2 2) 10) (+ panel-y door-offset) 0) 
           (list (+ panel-x width2 (- door-offset)) (+ panel-y (/ height 2) (- 20)) 0))
  
  ;; Add equipment placeholders
  (setlayer "C-EQUIPMENT")
  (command "_RECTANGLE" 
           (list (+ panel-x 100) (+ panel-y 200) 0) 
           (list (+ panel-x 200) (+ panel-y 300) 0))
  (command "_RECTANGLE" 
           (list (+ panel-x 400) (+ panel-y 200) 0) 
           (list (+ panel-x 500) (+ panel-y 300) 0))
  (command "_RECTANGLE" 
           (list (+ panel-x 100) (+ panel-y 800) 0) 
           (list (+ panel-x 200) (+ panel-y 900) 0))
  (command "_RECTANGLE" 
           (list (+ panel-x 400) (+ panel-y 800) 0) 
           (list (+ panel-x 500) (+ panel-y 900) 0))
  
  ;; Add "FRONT VIEW WITH ENCLOSURE DOORS SHOWN" label
  (setlayer "C-TEXT")
  (command "_TEXT" "J" "MC" 
           (list (+ panel-x (/ width2 2)) (+ panel-y height 50) 0) 
           30 0 "FRONT VIEW WITH ENCLOSURE DOORS SHOWN")
  
  ;; Update current x position for next panel
  (setq curr-x (+ curr-x width2 100))
  
  ;; Draw right panel (800mm) - "FRONT VIEW WITH DOORS REMOVED"
  (setlayer "C-ENCLOSURE")
  (setq panel-x curr-x)
  (setq panel-y curr-y)
  (command "_RECTANGLE" 
           (list panel-x panel-y 0) 
           (list (+ panel-x width3) (+ panel-y height) 0))
  
  ;; Add guide trays
  (setlayer "C-GUIDE-TRAY")
  (command "_RECTANGLE" 
           (list (+ panel-x 100) (+ panel-y 350) 0) 
           (list (+ panel-x 700) (+ panel-y 390) 0))
  (command "_RECTANGLE" 
           (list (+ panel-x 100) (+ panel-y 650) 0) 
           (list (+ panel-x 700) (+ panel-y 690) 0))
  (command "_RECTANGLE" 
           (list (+ panel-x 100) (+ panel-y 950) 0) 
           (list (+ panel-x 700) (+ panel-y 990) 0))
  
  ;; Add "GUIDE TRAY" labels
  (setlayer "C-TEXT")
  (command "_TEXT" "J" "MC" 
           (list (+ panel-x 400) (+ panel-y 370) 0) 
           20 0 "GUIDE TRAY")
  (command "_TEXT" "J" "MC" 
           (list (+ panel-x 400) (+ panel-y 670) 0) 
           20 0 "GUIDE TRAY")
  (command "_TEXT" "J" "MC" 
           (list (+ panel-x 400) (+ panel-y 970) 0) 
           20 0 "GUIDE TRAY")
  
  ;; Add "FRONT VIEW WITH DOORS REMOVED" label
  (command "_TEXT" "J" "MC" 
           (list (+ panel-x (/ width3 2)) (+ panel-y height 50) 0) 
           30 0 "FRONT VIEW WITH DOORS REMOVED