// Waits for Streamlit to answer, then hands over.
const page = new URLSearchParams(location.search).get('page');
const started = Date.now();

async function check() {
  try {
    const { ready, url } = await (await fetch('/api/workspace')).json();
    if (ready) {
      document.getElementById('wake').src = '/static/img/tapper-happy.svg';
      location.replace(page ? `${url}/?page=${encodeURIComponent(page)}` : url);
      return;
    }
  } catch { /* the site itself is restarting: keep waiting */ }
  if (Date.now() - started > 30000) {
    document.getElementById('wake').src = '/static/img/tapper-puzzled.svg';
    document.getElementById('wake-title').textContent = 'The workspace isn’t answering';
    document.getElementById('wake-text').textContent = 'Start it with “streamlit run app.py”. This page will open it as soon as it is up.';
  }
  setTimeout(check, 1000);
}
check();
