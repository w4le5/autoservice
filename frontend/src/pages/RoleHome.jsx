import { useAuth } from "../AuthContext.jsx";
import StateView from "../components/StateView.jsx";

/** Placeholder landing page of a role; real screens will replace it. */
export default function RoleHome({ title }) {
  const { user } = useAuth();

  return (
    <section>
      <h2>{title}</h2>
      <p>
        Signed in as <strong>{user.username}</strong>.
      </p>
      <StateView empty emptyMessage="Screens for this role will appear here." />
    </section>
  );
}
