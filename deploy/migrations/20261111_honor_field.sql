-- ============================================================================
-- 2026-11-11 · 荣誉字段迁移（幂等，可重复执行）
--
-- 用户需求：榜单/搜索命中行展示「荣誉」——当前总榜名次（实时）+ 历史已封周榜名次。
--   格式：总榜-top-10086,26年30周-top-21（英文逗号分隔）
--   ⚠️ 只存**已封榜的历史周榜**名次；总榜 / 本周 / 本月 恒为实时计算，不入库
--      （它们每小时都在变，写库会立刻过期）。
--
-- 安全：仅 ADD COLUMN / 建索引，不 DROP、不改既有列、不删数据。
-- ============================================================================

ALTER TABLE gh_repo ADD COLUMN IF NOT EXISTS honor_weeks text NOT NULL DEFAULT '';
ALTER TABLE gh_repo ADD COLUMN IF NOT EXISTS honor_updated_at timestamptz;

COMMENT ON COLUMN gh_repo.honor_weeks IS
  '已封周榜荣誉名次，按周次倒序，英文逗号分隔，例：26年30周-top-21,26年29周-top-15';
COMMENT ON COLUMN gh_repo.honor_updated_at IS '荣誉字段最近写入时间';

-- 只给「有荣誉」的行建部分索引，供荣誉回填/校验按需扫描（体积可忽略）
CREATE INDEX IF NOT EXISTS idx_gh_repo_honor_nonempty
  ON gh_repo (honor_updated_at DESC) WHERE honor_weeks <> '';

-- 搜索基础索引：项目名 / 语言常用过滤（库内已有 stars 索引）
CREATE INDEX IF NOT EXISTS idx_gh_repo_name_lower ON gh_repo (lower(name));
