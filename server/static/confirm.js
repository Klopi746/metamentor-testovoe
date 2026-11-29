const $ = id => document.getElementById(id);

export function confirmAction(title, details, accept, run, email = "") {
  const dialog = $("confirmDialog"), submit = $("confirmAccept"), cancel = $("confirmCancel");
  if (dialog.open) return;
  $("confirmTitle").textContent = title; $("confirmDetails").textContent = details;
  $("confirmAccount").textContent = email; $("confirmAccount").hidden = !email;
  $("confirmStatus").textContent = ""; submit.textContent = accept;
  cancel.onclick = () => dialog.close();
  dialog.oncancel = event => { if (submit.disabled) event.preventDefault(); };
  $("confirmForm").onsubmit = async event => {
    event.preventDefault();
    if (submit.disabled) return;
    cancel.disabled = submit.disabled = true;
    submit.textContent = "Подожди…";
    try { await run(); dialog.close(); }
    catch (error) { $("confirmStatus").textContent = error.message; }
    finally { cancel.disabled = submit.disabled = false; submit.textContent = accept; }
  };
  dialog.showModal(); cancel.focus();
}
