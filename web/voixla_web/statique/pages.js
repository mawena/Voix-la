// Confirmation avant une action destructrice : attribut data-confirmer sur un formulaire ou un bouton.
document.addEventListener('submit', e => {
  const f = e.target.closest('form[data-confirmer]');
  if (f && !confirm(f.dataset.confirmer)) e.preventDefault();
});
document.addEventListener('click', e => {
  const b = e.target.closest('button[data-confirmer]');
  if (b && !confirm(b.dataset.confirmer)) e.preventDefault();
});
