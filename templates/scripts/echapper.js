// templates/scripts/echapper.js — `escapeHtml`, SEULE fonction d'échappement du client (Convention §9 : on borne au
// serveur, on échappe au rendu). Sûre en texte comme en valeur d'attribut ; absent ⇒ ''.
// ⚠️ Jamais dans un `onclick="…('${x}')"` (l'entité casse la chaîne JS) ni pour `showToast` (textContent).

function escapeHtml(s) {
	return String(s ?? '').replace(/[&<>"']/g,
		c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
