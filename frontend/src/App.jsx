import { Navigate, Route, Routes } from "react-router-dom";
import Navbar from "./components/Navbar.jsx";
import Footer from "./components/Footer.jsx";
import PurchaseRecords from "./pages/PurchaseRecords.jsx";
import PendingInvoices from "./pages/PendingInvoices.jsx";
import VerifiedInvoices from "./pages/VerifiedInvoices.jsx";
import InvoiceExtract from "./pages/InvoiceExtract.jsx";
import InvoiceMatch from "./pages/InvoiceMatch.jsx";
import WriteVendor from "./pages/WriteVendor.jsx";

export default function App() {
  return (
    <div className="flex min-h-screen flex-col">
      <Navbar />
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6">
        <Routes>
          <Route path="/" element={<Navigate to="/pending" replace />} />
          <Route path="/purchases" element={<PurchaseRecords />} />
          <Route path="/pending" element={<PendingInvoices />} />
          <Route path="/pending/:id" element={<InvoiceExtract />} />
          <Route path="/pending/:id/match" element={<InvoiceMatch />} />
          <Route path="/pending/:id/write" element={<WriteVendor />} />
          <Route path="/verified" element={<VerifiedInvoices />} />
          <Route path="*" element={<Navigate to="/pending" replace />} />
        </Routes>
      </main>
      <Footer />
    </div>
  );
}
