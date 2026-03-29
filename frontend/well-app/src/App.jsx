// src/App.js
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import './index.css';
import { Sidebar, ToastContainer } from './components/Shared';
import Dashboard  from './pages/Dashboard';
import Predict    from './pages/Predict';
import History    from './pages/History';
import Reports    from './pages/Reports';
import Analytics  from './pages/Analytics';

export default function App() {
  return (
    <BrowserRouter>
      <div className="app-layout">
        <Sidebar />
        <div className="main-content">
          <Routes>
            <Route path="/"             element={<Dashboard />} />
            <Route path="/predict"      element={<Predict />} />
            <Route path="/history"      element={<History />} />
            <Route path="/history/:id"  element={<History />} />
            <Route path="/reports"      element={<Reports />} />
            <Route path="/analytics"    element={<Analytics />} />
          </Routes>
        </div>
      </div>
      <ToastContainer />
    </BrowserRouter>
  );
}