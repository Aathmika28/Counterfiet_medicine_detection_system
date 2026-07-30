
-- Roles enum & table
CREATE TYPE public.app_role AS ENUM ('consumer', 'pharmacist', 'manufacturer', 'admin');

CREATE TABLE public.profiles (
  id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  full_name TEXT,
  phone TEXT,
  avatar_url TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
GRANT SELECT, INSERT, UPDATE, DELETE ON public.profiles TO authenticated;
GRANT ALL ON public.profiles TO service_role;
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;

CREATE TABLE public.user_roles (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  role public.app_role NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(user_id, role)
);
GRANT SELECT ON public.user_roles TO authenticated;
GRANT ALL ON public.user_roles TO service_role;
ALTER TABLE public.user_roles ENABLE ROW LEVEL SECURITY;

-- Security definer role check
CREATE OR REPLACE FUNCTION public.has_role(_user_id UUID, _role public.app_role)
RETURNS BOOLEAN LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public
AS $$ SELECT EXISTS(SELECT 1 FROM public.user_roles WHERE user_id = _user_id AND role = _role) $$;

CREATE OR REPLACE FUNCTION public.current_user_roles()
RETURNS SETOF public.app_role LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public
AS $$ SELECT role FROM public.user_roles WHERE user_id = auth.uid() $$;

-- Auto profile + default consumer role on signup
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER LANGUAGE plpgsql SECURITY DEFINER SET search_path = public
AS $$
BEGIN
  INSERT INTO public.profiles (id, full_name)
  VALUES (NEW.id, COALESCE(NEW.raw_user_meta_data->>'full_name', ''));
  INSERT INTO public.user_roles (user_id, role) VALUES (NEW.id, 'consumer');
  RETURN NEW;
END; $$;

CREATE TRIGGER on_auth_user_created
AFTER INSERT ON auth.users FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- updated_at helper
CREATE OR REPLACE FUNCTION public.tg_set_updated_at()
RETURNS TRIGGER LANGUAGE plpgsql SET search_path = public
AS $$ BEGIN NEW.updated_at = now(); RETURN NEW; END; $$;

CREATE TRIGGER trg_profiles_updated BEFORE UPDATE ON public.profiles
FOR EACH ROW EXECUTE FUNCTION public.tg_set_updated_at();

-- profiles policies
CREATE POLICY "profiles self read" ON public.profiles FOR SELECT TO authenticated
  USING (auth.uid() = id OR public.has_role(auth.uid(), 'admin'));
CREATE POLICY "profiles self update" ON public.profiles FOR UPDATE TO authenticated
  USING (auth.uid() = id) WITH CHECK (auth.uid() = id);
CREATE POLICY "profiles self insert" ON public.profiles FOR INSERT TO authenticated
  WITH CHECK (auth.uid() = id);
CREATE POLICY "profiles admin all" ON public.profiles FOR ALL TO authenticated
  USING (public.has_role(auth.uid(), 'admin')) WITH CHECK (public.has_role(auth.uid(), 'admin'));

-- user_roles policies (read own; admin manage)
CREATE POLICY "roles read own" ON public.user_roles FOR SELECT TO authenticated
  USING (user_id = auth.uid() OR public.has_role(auth.uid(), 'admin'));
CREATE POLICY "roles admin manage" ON public.user_roles FOR ALL TO authenticated
  USING (public.has_role(auth.uid(), 'admin')) WITH CHECK (public.has_role(auth.uid(), 'admin'));

-- Manufacturers
CREATE TABLE public.manufacturers (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_id UUID REFERENCES auth.users(id) ON DELETE SET NULL,
  name TEXT NOT NULL,
  license_number TEXT,
  country TEXT,
  contact_email TEXT,
  contact_phone TEXT,
  website TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
GRANT SELECT, INSERT, UPDATE, DELETE ON public.manufacturers TO authenticated;
GRANT ALL ON public.manufacturers TO service_role;
ALTER TABLE public.manufacturers ENABLE ROW LEVEL SECURITY;
CREATE TRIGGER trg_manuf_updated BEFORE UPDATE ON public.manufacturers
FOR EACH ROW EXECUTE FUNCTION public.tg_set_updated_at();

CREATE POLICY "manuf read all auth" ON public.manufacturers FOR SELECT TO authenticated USING (true);
CREATE POLICY "manuf owner insert" ON public.manufacturers FOR INSERT TO authenticated
  WITH CHECK (auth.uid() = owner_id AND (public.has_role(auth.uid(),'manufacturer') OR public.has_role(auth.uid(),'admin')));
CREATE POLICY "manuf owner update" ON public.manufacturers FOR UPDATE TO authenticated
  USING (auth.uid() = owner_id OR public.has_role(auth.uid(),'admin'))
  WITH CHECK (auth.uid() = owner_id OR public.has_role(auth.uid(),'admin'));
CREATE POLICY "manuf admin delete" ON public.manufacturers FOR DELETE TO authenticated
  USING (public.has_role(auth.uid(),'admin'));

-- Medicines
CREATE TABLE public.medicines (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  manufacturer_id UUID REFERENCES public.manufacturers(id) ON DELETE SET NULL,
  registered_by UUID REFERENCES auth.users(id) ON DELETE SET NULL,
  name TEXT NOT NULL,
  generic_name TEXT,
  strength TEXT,
  form TEXT,
  description TEXT,
  barcode TEXT,
  qr_payload TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
GRANT SELECT, INSERT, UPDATE, DELETE ON public.medicines TO authenticated;
GRANT ALL ON public.medicines TO service_role;
ALTER TABLE public.medicines ENABLE ROW LEVEL SECURITY;
CREATE TRIGGER trg_med_updated BEFORE UPDATE ON public.medicines
FOR EACH ROW EXECUTE FUNCTION public.tg_set_updated_at();

CREATE POLICY "med read all auth" ON public.medicines FOR SELECT TO authenticated USING (true);
CREATE POLICY "med staff insert" ON public.medicines FOR INSERT TO authenticated
  WITH CHECK (
    public.has_role(auth.uid(),'pharmacist')
    OR public.has_role(auth.uid(),'manufacturer')
    OR public.has_role(auth.uid(),'admin')
  );
CREATE POLICY "med owner update" ON public.medicines FOR UPDATE TO authenticated
  USING (registered_by = auth.uid() OR public.has_role(auth.uid(),'admin'))
  WITH CHECK (registered_by = auth.uid() OR public.has_role(auth.uid(),'admin'));
CREATE POLICY "med admin delete" ON public.medicines FOR DELETE TO authenticated
  USING (public.has_role(auth.uid(),'admin'));

-- Batches
CREATE TABLE public.batches (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  medicine_id UUID NOT NULL REFERENCES public.medicines(id) ON DELETE CASCADE,
  batch_number TEXT NOT NULL,
  mfg_date DATE,
  expiry_date DATE,
  quantity INTEGER,
  packaging_notes TEXT,
  created_by UUID REFERENCES auth.users(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (medicine_id, batch_number)
);
GRANT SELECT, INSERT, UPDATE, DELETE ON public.batches TO authenticated;
GRANT ALL ON public.batches TO service_role;
ALTER TABLE public.batches ENABLE ROW LEVEL SECURITY;

CREATE POLICY "batches read auth" ON public.batches FOR SELECT TO authenticated USING (true);
CREATE POLICY "batches staff write" ON public.batches FOR ALL TO authenticated
  USING (
    created_by = auth.uid() OR public.has_role(auth.uid(),'admin')
    OR public.has_role(auth.uid(),'manufacturer')
  )
  WITH CHECK (
    public.has_role(auth.uid(),'manufacturer')
    OR public.has_role(auth.uid(),'pharmacist')
    OR public.has_role(auth.uid(),'admin')
  );

-- Reference images
CREATE TABLE public.reference_images (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  medicine_id UUID NOT NULL REFERENCES public.medicines(id) ON DELETE CASCADE,
  uploaded_by UUID REFERENCES auth.users(id) ON DELETE SET NULL,
  storage_path TEXT NOT NULL,
  image_type TEXT NOT NULL DEFAULT 'packaging', -- packaging|logo|tablet
  notes TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
GRANT SELECT, INSERT, UPDATE, DELETE ON public.reference_images TO authenticated;
GRANT ALL ON public.reference_images TO service_role;
ALTER TABLE public.reference_images ENABLE ROW LEVEL SECURITY;

CREATE POLICY "refimg read auth" ON public.reference_images FOR SELECT TO authenticated USING (true);
CREATE POLICY "refimg staff write" ON public.reference_images FOR ALL TO authenticated
  USING (uploaded_by = auth.uid() OR public.has_role(auth.uid(),'admin'))
  WITH CHECK (
    public.has_role(auth.uid(),'manufacturer')
    OR public.has_role(auth.uid(),'admin')
  );

-- QR records
CREATE TABLE public.qr_records (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  medicine_id UUID REFERENCES public.medicines(id) ON DELETE SET NULL,
  batch_id UUID REFERENCES public.batches(id) ON DELETE SET NULL,
  code TEXT NOT NULL UNIQUE,
  issued_by UUID REFERENCES auth.users(id) ON DELETE SET NULL,
  active BOOLEAN NOT NULL DEFAULT true,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
GRANT SELECT, INSERT, UPDATE, DELETE ON public.qr_records TO authenticated;
GRANT ALL ON public.qr_records TO service_role;
ALTER TABLE public.qr_records ENABLE ROW LEVEL SECURITY;

CREATE POLICY "qr read auth" ON public.qr_records FOR SELECT TO authenticated USING (true);
CREATE POLICY "qr staff write" ON public.qr_records FOR ALL TO authenticated
  USING (issued_by = auth.uid() OR public.has_role(auth.uid(),'admin'))
  WITH CHECK (
    public.has_role(auth.uid(),'manufacturer')
    OR public.has_role(auth.uid(),'admin')
  );

-- Verification history
CREATE TYPE public.verification_decision AS ENUM ('genuine', 'suspicious', 'counterfeit', 'inconclusive');

CREATE TABLE public.verification_history (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  medicine_id UUID REFERENCES public.medicines(id) ON DELETE SET NULL,
  image_path TEXT,
  ocr_text TEXT,
  qr_result JSONB,
  packaging_result JSONB,
  texture_result JSONB,
  detection_result JSONB,
  classification_result JSONB,
  explanation JSONB,
  risk_score NUMERIC,
  decision public.verification_decision NOT NULL DEFAULT 'inconclusive',
  pipeline_stage TEXT,
  error_message TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
GRANT SELECT, INSERT, UPDATE, DELETE ON public.verification_history TO authenticated;
GRANT ALL ON public.verification_history TO service_role;
ALTER TABLE public.verification_history ENABLE ROW LEVEL SECURITY;

CREATE INDEX idx_vh_user ON public.verification_history(user_id, created_at DESC);

CREATE POLICY "vh self read" ON public.verification_history FOR SELECT TO authenticated
  USING (user_id = auth.uid() OR public.has_role(auth.uid(),'admin'));
CREATE POLICY "vh self insert" ON public.verification_history FOR INSERT TO authenticated
  WITH CHECK (user_id = auth.uid());
CREATE POLICY "vh self update" ON public.verification_history FOR UPDATE TO authenticated
  USING (user_id = auth.uid() OR public.has_role(auth.uid(),'admin'))
  WITH CHECK (user_id = auth.uid() OR public.has_role(auth.uid(),'admin'));
CREATE POLICY "vh admin delete" ON public.verification_history FOR DELETE TO authenticated
  USING (public.has_role(auth.uid(),'admin'));

-- Reports (PDF)
CREATE TABLE public.reports (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  verification_id UUID NOT NULL REFERENCES public.verification_history(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  pdf_path TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
GRANT SELECT, INSERT, UPDATE, DELETE ON public.reports TO authenticated;
GRANT ALL ON public.reports TO service_role;
ALTER TABLE public.reports ENABLE ROW LEVEL SECURITY;

CREATE POLICY "reports self read" ON public.reports FOR SELECT TO authenticated
  USING (user_id = auth.uid() OR public.has_role(auth.uid(),'admin'));
CREATE POLICY "reports self insert" ON public.reports FOR INSERT TO authenticated
  WITH CHECK (user_id = auth.uid());

-- Evaluation results (admin only)
CREATE TABLE public.evaluation_results (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  module TEXT NOT NULL, -- classification|ocr|qr|packaging|counterfeit
  metric TEXT NOT NULL, -- accuracy|precision|f1|cer|wer|...
  value NUMERIC NOT NULL,
  extra JSONB,
  evaluated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  created_by UUID REFERENCES auth.users(id) ON DELETE SET NULL
);
GRANT SELECT, INSERT, UPDATE, DELETE ON public.evaluation_results TO authenticated;
GRANT ALL ON public.evaluation_results TO service_role;
ALTER TABLE public.evaluation_results ENABLE ROW LEVEL SECURITY;

CREATE POLICY "eval admin only" ON public.evaluation_results FOR ALL TO authenticated
  USING (public.has_role(auth.uid(),'admin')) WITH CHECK (public.has_role(auth.uid(),'admin'));

-- Scan logs (admin visibility)
CREATE TABLE public.scan_logs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES auth.users(id) ON DELETE SET NULL,
  verification_id UUID REFERENCES public.verification_history(id) ON DELETE SET NULL,
  level TEXT NOT NULL DEFAULT 'info',
  stage TEXT,
  message TEXT,
  details JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
GRANT SELECT, INSERT, UPDATE, DELETE ON public.scan_logs TO authenticated;
GRANT ALL ON public.scan_logs TO service_role;
ALTER TABLE public.scan_logs ENABLE ROW LEVEL SECURITY;

CREATE POLICY "logs self read" ON public.scan_logs FOR SELECT TO authenticated
  USING (user_id = auth.uid() OR public.has_role(auth.uid(),'admin'));
CREATE POLICY "logs self insert" ON public.scan_logs FOR INSERT TO authenticated
  WITH CHECK (user_id = auth.uid());
CREATE POLICY "logs admin manage" ON public.scan_logs FOR ALL TO authenticated
  USING (public.has_role(auth.uid(),'admin')) WITH CHECK (public.has_role(auth.uid(),'admin'));
