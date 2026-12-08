// Render the existing Arithmatex delimiters with KaTeX.
document$.subscribe(function () {
  document.querySelectorAll('.arithmatex').forEach(function (element) {
    var tex = element.textContent;
    var displayMode = tex.startsWith('\\[');
    katex.render(tex.slice(2, -2), element, { displayMode: displayMode });
  });
});
