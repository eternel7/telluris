// dev/_echapper.js — pose le VRAI `escapeHtml` (templates/scripts/echapper.js) en global, pour les harnais.
const fs = require('fs');
const path = require('path');
require('vm').runInThisContext(fs.readFileSync(
	path.join(__dirname, '..', 'templates', 'scripts', 'echapper.js'), 'utf8'));
