import DocManager from '../components/DocManager.jsx';
import { api } from '../api.js';

export default function AdminGuides() {
  return (
    <DocManager
      title="University guides"
      intro="Upload the official PDFs. Every student can ask the wizard questions about them."
      emptyText="No guides yet. Upload the first PDF to open the library."
      source={api.university}
    />
  );
}
