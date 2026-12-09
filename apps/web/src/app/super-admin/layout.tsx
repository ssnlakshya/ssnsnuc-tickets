import { WorkspaceShell } from "@/components/WorkspaceShell";

export default function SuperAdminLayout({ children }: { children: React.ReactNode }) {
  return <WorkspaceShell mode="super-admin">{children}</WorkspaceShell>;
}
