-- Apply once before enabling POST /auth/account/delete.
-- Preserve order/payment audit data while removing its link to the deleted profile.

ALTER TABLE public.orders
    ALTER COLUMN user_id DROP NOT NULL;

ALTER TABLE public.orders
    DROP CONSTRAINT IF EXISTS orders_user_id_fkey;

ALTER TABLE public.orders
    ADD CONSTRAINT orders_user_id_fkey
    FOREIGN KEY (user_id)
    REFERENCES public.profiles(id)
    ON DELETE SET NULL;

ALTER TABLE public.order_returns
    ALTER COLUMN user_id DROP NOT NULL;

ALTER TABLE public.order_returns
    DROP CONSTRAINT IF EXISTS order_returns_user_id_fkey;

ALTER TABLE public.order_returns
    ADD CONSTRAINT order_returns_user_id_fkey
    FOREIGN KEY (user_id)
    REFERENCES public.profiles(id)
    ON DELETE SET NULL;

CREATE OR REPLACE FUNCTION public.anonymize_account_data_before_profile_delete()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
BEGIN
    UPDATE public.orders
       SET user_id = NULL,
           destination_cep = NULL,
           tracking_code = NULL
     WHERE user_id = OLD.id;

    UPDATE public.order_returns
       SET user_id = NULL,
           reason = 'Solicitação removida após exclusão da conta'
     WHERE user_id = OLD.id;

    WITH removed_memberships AS (
        DELETE FROM public.chat_room_members AS membership
         WHERE membership.user_id = OLD.id
        RETURNING membership.room_id
    )
    DELETE FROM public.chat_rooms AS room
    USING (SELECT DISTINCT room_id FROM removed_memberships) AS removed
     WHERE room.id = removed.room_id
       AND NOT EXISTS (
           SELECT 1
             FROM public.chat_room_members AS remaining_members
            WHERE remaining_members.room_id = room.id
       );

    RETURN OLD;
END;
$function$;

REVOKE ALL ON FUNCTION public.anonymize_account_data_before_profile_delete()
    FROM PUBLIC, anon, authenticated;

DROP TRIGGER IF EXISTS trg_profiles_account_data_before_delete
    ON public.profiles;

CREATE TRIGGER trg_profiles_account_data_before_delete
BEFORE DELETE ON public.profiles
FOR EACH ROW
EXECUTE FUNCTION public.anonymize_account_data_before_profile_delete();

CREATE TABLE IF NOT EXISTS public.account_deletion_migration (
    singleton boolean PRIMARY KEY DEFAULT TRUE CHECK (singleton),
    applied_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.account_deletion_migration ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.account_deletion_migration
    FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE public.account_deletion_migration TO service_role;

INSERT INTO public.account_deletion_migration (singleton)
VALUES (TRUE)
ON CONFLICT (singleton) DO UPDATE SET applied_at = now();
