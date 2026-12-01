import { Router } from "express";
import { requireAuth } from "../middleware/auth";
import { getOverallLeaderboard } from "../controllers/leaderboard.controller";

/**
 * /leaderboard router — requires a Supabase Bearer JWT.
 *
 *   GET /leaderboard/overall  → all E[X] users
 */
const router = Router();

router.get("/overall", requireAuth, getOverallLeaderboard);

export default router;
