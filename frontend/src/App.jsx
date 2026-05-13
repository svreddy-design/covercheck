import { BrowserRouter, Routes, Route } from 'react-router-dom'
import './styles/tokens.css'
import NavBar from './components/NavBar'
import Home from './pages/Home'
import CheckDetail from './pages/CheckDetail'
import History from './pages/History'
import AdminQueue from './pages/AdminQueue'

export default function App() {
  return (
    <BrowserRouter>
      <NavBar />
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/checks/:callId" element={<CheckDetail />} />
        <Route path="/history" element={<History />} />
        <Route path="/admin" element={<AdminQueue />} />
      </Routes>
    </BrowserRouter>
  )
}
