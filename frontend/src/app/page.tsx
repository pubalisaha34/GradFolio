import { redirect } from "next/navigation";

/** The home page simply sends visitors to the login page. */
export default function Home() {
  redirect("/login");
}
