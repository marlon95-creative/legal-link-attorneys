import { PageHead } from '../components/ui.jsx';
import { CaseTracker } from '../components/tracker.jsx';

export default function Tracker() {
  return (
    <>
      <PageHead title="Case tracker" sub="Every registered case at a glance, in the same order each time: parties, nature, lawyers, judges, billing, documents, court orders, decision, proceedings. Read-only, so colleagues can follow progress without disturbing each other." />
      <CaseTracker />
    </>
  );
}
