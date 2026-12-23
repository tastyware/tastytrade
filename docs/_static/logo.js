// Sphinx Immaterial labels both logo links with the documentation title.
for (const logo of document.querySelectorAll('a[data-md-component="logo"]')) {
  logo.title = 'tastyware homepage';
  logo.setAttribute('aria-label', logo.title);
}
