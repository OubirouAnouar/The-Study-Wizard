import DocManager from '../components/DocManager.jsx';
import { api } from '../api.js';

export default function StudentDocs() {
  return (
    <DocManager
      title="My PDFs"
      intro="Upload your own course PDFs. Only you can see them and ask questions about them."
      emptyText="You haven't uploaded anything yet. Add a PDF, then ask about it in the chat."
      source={api.mine}
    />
  );
}
