# ============================================================
# FAERS Warehouse Builder (R version)
# Author: Le Tran Quynh Chau
# Description:
#   Build DuckDB warehouse from FAERS RDS files (Q1)
# Output:
#   data_warehouse/faers_24Q1.duckdb
# ============================================================

# Install packages if needed
# install.packages("duckdb")
# install.packages("DBI")
# install.packages("dplyr")
# install.packages("data.table")

library(DBI)
library(duckdb)
library(dplyr)
library(data.table)

# ---- Config ----
year <- "24"
quarters <- c("Q1")  # Process all quarters

# Auto-detect data folder
base_dir <- list.dirs("Data", recursive = FALSE, full.names = TRUE)[1]

output_dir <- "data_warehouse"
output_path <- file.path(output_dir, paste0("faers_", year, ".duckdb"))

# ---- Setup ----
if (!dir.exists(output_dir)) dir.create(output_dir, recursive = TRUE)

cat("\n============================================================\n")
cat(sprintf("Auto-detected data folder: %s\n", base_dir))
cat(sprintf("Building FAERS Warehouse: 20%s\n", year))
cat(sprintf("Working Directory: %s\n", getwd()))
cat(sprintf("Base Data Folder: %s\n", normalizePath(base_dir)))
cat(sprintf("Output Warehouse: %s\n", normalizePath(output_path)))
cat("============================================================\n\n")

# ---- Connect ----
con <- dbConnect(duckdb::duckdb(), dbdir = output_path, read_only = FALSE)

# ---- Function to load and register quarterly tables ----
load_quarter <- function(qtr) {
  qname <- paste0(year, qtr)
  qdir <- file.path(base_dir, qname, "RDS")
  cat(sprintf("\nLoading %s from: %s\n", qname, qdir))
  
  if (!dir.exists(qdir)) {
    warning(sprintf("RDS folder not found: %s", qdir))
    return(invisible(NULL))
  }
  
  rds_files <- list.files(qdir, pattern = "\\.rds$", full.names = TRUE, ignore.case = TRUE)
  if (length(rds_files) == 0) {
    warning(sprintf("No .rds files found in %s", qdir))
    return(invisible(NULL))
  }
  
  cat(sprintf("Found %d RDS files to process\n", length(rds_files)))
  
  for (f in rds_files) {
    tbl_name <- tolower(gsub("\\.rds$", "", basename(f), ignore.case = TRUE))
    full_tbl_name <- paste0("faers_", year, qtr, "_", tbl_name)
    
    cat(sprintf("  ↪ Reading %s ...\n", basename(f)))
    
    df <- tryCatch({
      readRDS(f)
    }, error = function(e) {
      warning(sprintf("Failed to read %s: %s", f, e$message))
      return(NULL)
    })
    
    if (is.null(df)) next
    
    # 🔧 FIX: Convert data.table/tibble to data.frame
    if (inherits(df, "data.table")) {
      cat(sprintf("Converting data.table to data.frame (%d rows)\n", nrow(df)))
      df <- as.data.frame(df)
    } else if (inherits(df, "tbl_df")) {
      cat(sprintf("Converting tibble to data.frame (%d rows)\n", nrow(df)))
      df <- as.data.frame(df)
    } else if (!inherits(df, "data.frame")) {
      cat(sprintf("Converting to data.frame (%d rows)\n", nrow(df)))
      df <- as.data.frame(df)
    }
    
    # Write to DuckDB with progress tracking
    cat(sprintf("Writing to DuckDB: %s (%d rows, %d cols)\n", 
                full_tbl_name, nrow(df), ncol(df)))
    
    write_start <- Sys.time()
    
    tryCatch({
      # For large tables (>10M rows), use batch writing with progress
      if (nrow(df) > 10000000) {
        cat(sprintf("Large table detected (%.1fM rows), using batch mode...\n", 
                    nrow(df)/1e6))
        
        # Create empty table first
        dbWriteTable(con, full_tbl_name, df[0, ], overwrite = TRUE)
        
        # Write in batches of 3M rows (smaller = more progress updates)
        batch_size <- 3000000
        n_batches <- ceiling(nrow(df) / batch_size)
        
        cat(sprintf("Writing %d batches of ~%.1fM rows each\n", 
                    n_batches, batch_size/1e6))
        
        for (i in 1:n_batches) {
          batch_start <- Sys.time()
          
          start_row <- (i - 1) * batch_size + 1
          end_row <- min(i * batch_size, nrow(df))
          batch <- df[start_row:end_row, ]
          
          dbWriteTable(con, full_tbl_name, batch, append = TRUE)
          
          batch_elapsed <- as.numeric(Sys.time() - batch_start)
          pct <- round((i / n_batches) * 100)
          
          # Progress bar
          bar_length <- 20
          filled <- round(bar_length * i / n_batches)
          bar <- paste0(
            "[", 
            paste(rep("█", filled), collapse = ""),
            paste(rep("░", bar_length - filled), collapse = ""),
            "]"
          )
          
          cat(sprintf("    %s %3d%% | Batch %d/%d (%.1fs)\n", 
                      bar, pct, i, n_batches, batch_elapsed))
          
          # Force garbage collection between batches
          gc(verbose = FALSE)
        }
      } else {
        # Small table, write directly
        dbWriteTable(con, full_tbl_name, df, overwrite = TRUE)
      }
      
      elapsed <- as.numeric(Sys.time() - write_start)
      cat(sprintf("Saved %s (%.1f seconds, %.2f MB/s)\n", 
                  full_tbl_name, elapsed, 
                  (object.size(df) / 1024^2) / elapsed))
      
    }, error = function(e) {
      warning(sprintf("Failed to write %s: %s", full_tbl_name, e$message))
    })
    
    # Clean up memory
    rm(df)
    gc(verbose = FALSE)
  }
  
  invisible(NULL)
}

# ---- Loop over quarters ----
cat("\nProcessing quarters...\n")
for (qtr in quarters) {
  load_quarter(qtr)
}

# ---- Merge all quarters ----
cat("\n>>> Merging quarterly tables into unified views...\n")

tables <- dbListTables(con)
cat(sprintf("Total tables in database: %d\n", length(tables)))

# Extract unique table names (without quarter prefix)
core_tables <- unique(gsub("faers_\\d{2}Q[1-4]_", "", tables))
cat(sprintf("Unique table types: %d\n", length(core_tables)))

for (tbl in core_tables) {
  q_tables <- grep(paste0("_", tbl, "$"), tables, value = TRUE)
  
  if (length(q_tables) > 0) {
    view_name <- paste0("faers_", year, "_", tbl, "_all")
    
    union_sql <- paste(
      "CREATE OR REPLACE VIEW",
      view_name,
      "AS",
      paste(paste("SELECT * FROM", q_tables), collapse = " UNION ALL ")
    )
    
    tryCatch({
      dbExecute(con, union_sql)
      
      # Get row count
      count_sql <- sprintf("SELECT COUNT(*) as cnt FROM %s", view_name)
      row_count <- dbGetQuery(con, count_sql)$cnt
      
      cat(sprintf("Unified view: %s (%s rows)\n", view_name, format(row_count, big.mark = ",")))
    }, error = function(e) {
      warning(sprintf("Failed to create view %s: %s", view_name, e$message))
    })
  }
}

# ---- Summary Statistics ----
cat("\n📊 WAREHOUSE SUMMARY\n")
cat("============================================================\n")

all_tables <- dbListTables(con)
cat(sprintf("Total objects (tables + views): %d\n\n", length(all_tables)))

# List tables by type
quarterly_tables <- grep("^faers_\\d{2}Q[1-4]_", all_tables, value = TRUE)
unified_views <- grep("_all$", all_tables, value = TRUE)

cat(sprintf("Quarterly tables: %d\n", length(quarterly_tables)))
cat(sprintf("Unified views: %d\n\n", length(unified_views)))

# Show unified views with row counts
if (length(unified_views) > 0) {
  cat("Unified Views:\n")
  for (view in unified_views) {
    tryCatch({
      count <- dbGetQuery(con, sprintf("SELECT COUNT(*) as cnt FROM %s", view))$cnt
      cat(sprintf("  • %s: %s rows\n", view, format(count, big.mark = ",")))
    }, error = function(e) {
      cat(sprintf("  • %s: (error counting)\n", view))
    })
  }
}

cat("\nAll quarterly data successfully merged!\n")

# ---- Close connection ----
dbDisconnect(con, shutdown = TRUE)

cat("\n============================================================\n")
cat("FAERS Warehouse build completed successfully.\n")
cat(sprintf("Database saved to: %s\n", normalizePath(output_path)))
cat("============================================================\n\n")