import { WorkspaceShell } from "@/components/WorkspaceShell";

export default function ClubAdminLayout({ children }: { children: React.ReactNode }) {
  return <WorkspaceShell mode="admin">{children}</WorkspaceShell>;
}
