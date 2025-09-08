; --- AI3D PRO (generated) ---
; Strategy: extrusion | Height: 173.643420
(defun c:AI3D (/ _oldce _oldos _oldla _oldde ss i ent
                 _th= _isClosed _mkSS _explodeInserts _count _autoH h preR postR)

  (defun _th= (e th / ed r) (setq ed (entget e))
    (if (setq r (assoc 39 ed)) (entmod (subst (cons 39 th) r ed))
      (entmod (append ed (list (cons 39 th))))) )

  (defun _isClosed (e / ed f) (setq ed (entget e) f (cdr (assoc 70 ed)))
    (and f (= 1 (logand f 1))) )

  (defun _mkSS (pred src / j out e) (setq j 0 out (ssadd))
    (while (< j (sslength src))
      (setq e (ssname src j))
      (if (pred e) (ssadd e out))
      (setq j (1+ j)))
    out)

  (defun _explodeInserts (/ s) (repeat 3 (if (setq s (ssget "X" '((0 . "INSERT")))) (command "_.EXPLODE" s ""))))

  (defun _count (flt / s) (if (setq s (ssget "X" flt)) (sslength s) 0))

  (defun _autoH (/ mn mx dx dy d)
    (setq mn (getvar "EXTMIN") mx (getvar "EXTMAX"))
    (if (and mn mx)
      (progn
        (setq dx (abs (- (car mx)  (car mn))))
        (setq dy (abs (- (cadr mx) (cadr mn))))
        (setq d (sqrt (+ (* dx dx) (* dy dy))))
        (max 1.0 (* 0.02 d))
      )
      15.0))

  (setq _oldce (getvar "CMDECHO")
        _oldos (getvar "OSMODE")
        _oldla (getvar "CLAYER")
        _oldde (getvar "DELOBJ"))
  (setvar "CMDECHO" 0)
  (setvar "OSMODE" 0)
  (setvar "DELOBJ" 0)
  (command "_.UNDO" "_BEGIN")

  (vl-catch-all-apply
    '(lambda ()
       (if (= (getvar "TILEMODE") 0) (command "_.MSPACE"))
       (command "_.UCS" "_W")
       (command "._-LAYER" "_THAW" "*" "" "_ON" "*" "" "_UNLOCK" "*" "")
       (command "._ZOOM" "_E")

       ; Choose height: AI value or auto
       (setq h 173.643420)
       (if (< h 0.001) (setq h (_autoH)))
       (princ (strcat "\nAI3D: Using extrusion height = " (rtos h 2 3)))

       (princ "\nAI3D: Exploding blocks (up to 3 levels)...")
       (_explodeInserts)

       (princ (strcat
         "\nCounts | Circles:" (itoa (_count '((0 . "CIRCLE"))))
         "  LWP:" (itoa (_count '((0 . "LWPOLYLINE"))))
         "  PLINE:" (itoa (_count '((0 . "POLYLINE"))))
         "  Lines:" (itoa (_count '((0 . "LINE"))))
         "  Arcs:" (itoa (_count '((0 . "ARC")))) ))

       (if (not (tblsearch "LAYER" "CAD-SOLIDS")) (command "._-LAYER" "_M" "CAD-SOLIDS" "_C" "3" "" ""))
       (setvar "CLAYER" "CAD-SOLIDS")

       ; 1) CIRCLE -> EXTRUDE
       (if (setq ss (ssget "X" '((0 . "CIRCLE"))))
         (progn (princ "\nExtruding CIRCLEs...") (command "_.EXTRUDE" ss "" h 0.0)) )

       ; 2) CLOSED LWPOLYLINE -> EXTRUDE
       (if (setq ss (ssget "X" '((0 . "LWPOLYLINE"))))
         (progn (setq ss (_mkSS '_isClosed ss))
                (if (> (sslength ss) 0)
                  (progn (princ "\nExtruding closed LWPOLYLINEs...")
                         (command "_.EXTRUDE" ss "" h 0.0)) )))

       ; 3) CLOSED POLYLINE (heavy) -> EXTRUDE
       (if (setq ss (ssget "X" '((0 . "POLYLINE"))))
         (progn (setq ss (_mkSS '_isClosed ss))
                (if (> (sslength ss) 0)
                  (progn (princ "\nExtruding closed POLYLINEs...")
                         (command "_.EXTRUDE" ss "" h 0.0)) )))

       ; 4) LINE + ARC loops -> REGION -> EXTRUDE
       (princ "\nCreating REGIONs from LINE/ARC loops...")
       (setq preR (_count '((0 . "REGION"))))
       (if (setq ss (ssget "X" '((0 . "LINE,ARC"))))
         (command "_.REGION" ss ""))
       (setq postR (_count '((0 . "REGION"))))
       (if (> postR preR)
         (progn
           (princ (strcat "\nExtruding " (itoa (- postR preR)) " new REGION(s)..."))
           (if (setq ss (ssget "X" '((0 . "REGION")))) (command "_.EXTRUDE" ss "" h 0.0))
         )
       )

       ; 5) Give LINEs small thickness
       (if (setq ss (ssget "X" '((0 . "LINE"))))
         (progn (princ "\nThickening LINEs (1.5)...")
                (setq i 0) (while (< i (sslength ss)) (_th= (ssname ss i) 1.5) (setq i (1+ i)))) )

       (command "._-VIEW" "_S" "_SE Isometric")
       (command "._VSCURRENT" "_Conceptual")
       (command "._ZOOM" "_E")
    ))

  (command "_.UNDO" "_END")
  (setvar "CLAYER" _oldla)
  (setvar "OSMODE" _oldos)
  (setvar "CMDECHO" _oldce)
  (setvar "DELOBJ" _oldde)
  (princ "\nAI3D: Done.")
  (princ)
)
(AI3D)
