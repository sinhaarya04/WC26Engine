import { Router } from "express";
import { requireAuth } from "../middleware/auth";
import { getMe } from "../controllers/auth.controller";

/**
 * /auth router. Auth is handled by Supabase; this just exposes the
 * current user's profile for the frontend.
 *
 *   GET /auth/me — returns { user: { id, name, email } }
 */
const router = Router();

router.get("/me", requireAuth, getMe);

export default router;
