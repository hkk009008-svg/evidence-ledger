import { useEffect, useRef, type RefObject } from "react";

export interface ConfirmDialogProps {
  readonly open: boolean;
  readonly title: string;
  readonly description: string;
  readonly confirmLabel: string;
  readonly onConfirm: () => void;
  readonly onCancel: () => void;
  readonly returnFocusRef?: RefObject<HTMLElement | null>;
}

export function ConfirmDialog({ open, title, description, confirmLabel, onConfirm, onCancel, returnFocusRef }: ConfirmDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const priorFocus = useRef<HTMLElement | null>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog === null) return;
    if (open) {
      priorFocus.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
      if (!dialog.open) {
        if (typeof dialog.showModal === "function") dialog.showModal();
        else dialog.setAttribute("open", "");
      }
      dialog.querySelector<HTMLButtonElement>("button")?.focus();
    } else if (dialog.open) {
      if (typeof dialog.close === "function") dialog.close();
      else dialog.removeAttribute("open");
    }
  }, [open]);

  function close(callback: () => void) {
    const dialog = dialogRef.current;
    if (dialog !== null) {
      if (typeof dialog.close === "function") dialog.close();
      else dialog.removeAttribute("open");
    }
    callback();
    (returnFocusRef?.current ?? priorFocus.current)?.focus();
  }

  return (
    <dialog ref={dialogRef} aria-labelledby="confirm-dialog-title" aria-describedby="confirm-dialog-description" onCancel={(event) => { event.preventDefault(); close(onCancel); }}>
      <h2 id="confirm-dialog-title">{title}</h2>
      <p id="confirm-dialog-description">{description}</p>
      <div className="dialog-actions">
        <button type="button" onClick={() => close(onCancel)}>취소</button>
        <button type="button" onClick={() => close(onConfirm)}>{confirmLabel}</button>
      </div>
    </dialog>
  );
}
