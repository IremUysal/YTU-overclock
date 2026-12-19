import { createRoot } from 'react-dom/client'
import '@fontsource/ibm-plex-sans/latin-ext-400.css'
import '@fontsource/ibm-plex-sans/latin-400.css'
import '@fontsource/ibm-plex-sans/latin-ext-600.css'
import '@fontsource/ibm-plex-sans/latin-600.css'
import '@fontsource/ibm-plex-sans-condensed/latin-ext-700.css'
import '@fontsource/ibm-plex-sans-condensed/latin-700.css'
import './style.css'
import App from './App.jsx'

createRoot(document.getElementById('root')).render(<App />)
