;;; Read-only inventory. Load only after explicit human review.
(defun c:CADSKILLREPORT (/ ss i x e k n a totals pair)
  (setq ss (ssget "_X" '((410 . "Model"))) i 0 totals nil)
  (if ss
    (repeat (sslength ss)
      (setq x (ssname ss i) e (entget x) k (cdr (assoc 0 e)) pair (assoc k totals))
      (setq totals (if pair (subst (cons k (1+ (cdr pair))) pair totals)
                            (cons (cons k 1) totals)))
      (if (= k "DIMENSION")
        (progn
          (setq n (cdr (assoc 42 e)) a (cdr (assoc 1 e)))
          (princ (strcat "\nDIM " (cdr (assoc 5 e)) " value="))
          (prin1 n) (princ " text=") (prin1 a)))
      (setq i (1+ i))))
  (princ "\nModel counts: ") (prin1 totals) (princ))
