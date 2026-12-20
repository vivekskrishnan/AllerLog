// View: the severe-reaction notice (BR-14). The app gives no other emergency advice.
export default function MedicalNotice() {
  return (
    <p role="alert" className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-900">
      <b>Severity 5 is a severe reaction.</b> If you have trouble breathing, swelling of the face or
      throat, or feel unsafe, get medical help now. This app can&rsquo;t give emergency advice.
    </p>
  );
}
