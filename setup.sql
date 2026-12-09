-- Enable the pgvector extension to work with embedding vectors
create extension if not exists vector;

create table public.documents (
    id uuid default gen_random_uuid() primary key,
    filename text not null,
    category text,
    record_type text,
    keywords jsonb,
    body_parts jsonb,
    summary text,
    page_count integer,
    file_url text,
    extracted_text text,
    embedding vector(384),
    uploaded_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- Disable Row Level Security on the table so your backend can freely insert and read records
alter table public.documents disable row level security;

-- Create the storage bucket for PDF files
insert into storage.buckets (id, name, public) 
values ('medical-documents', 'medical-documents', true)
on conflict (id) do nothing;

-- Allow public access to view and upload files
create policy "Public Access" on storage.objects for select using (bucket_id = 'medical-documents');
create policy "Public Insert" on storage.objects for insert with check (bucket_id = 'medical-documents');

-- Create a function to search for documents based on their vector embeddings
create or replace function match_documents (
  query_embedding vector(384),
  match_count int default 5
) returns table (
  id uuid,
  filename text,
  category text,
  record_type text,
  keywords jsonb,
  body_parts jsonb,
  summary text,
  file_url text,
  page_count integer,
  uploaded_at timestamp with time zone,
  similarity float
)
language plpgsql
as $$
begin
  return query
  select
    documents.id,
    documents.filename,
    documents.category,
    documents.record_type,
    documents.keywords,
    documents.body_parts,
    documents.summary,
    documents.file_url,
    documents.page_count,
    documents.uploaded_at,
    1 - (documents.embedding <=> query_embedding) as similarity
  from documents
  order by documents.embedding <=> query_embedding
  limit match_count;
end;
$$;
