// goexact: exact "who calls this" links for a Go repo, using only the standard library's type checker.
// Input: `go list -deps -json` output. Output: TSV caller_file caller_line callee_file callee_line call_line.
package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"go/ast"
	"go/parser"
	"go/token"
	"go/types"
	"os"
	"path/filepath"
	"strings"
)

type P struct {
	ImportPath, Dir string
	GoFiles         []string
	ImportMap       map[string]string
	Standard        bool
}
type imp struct {
	m    map[string]*types.Package
	remap map[string]string
}

func (i imp) Import(p string) (*types.Package, error) {
	if p == "unsafe" { return types.Unsafe, nil }
	if r, ok := i.remap[p]; ok { p = r }
	if x := i.m[p]; x != nil { return x, nil }
	return nil, fmt.Errorf("missing %s", p)
}
func main() {
	root := os.Args[2]
	f, _ := os.Open(os.Args[1])
	d := json.NewDecoder(bufio.NewReaderSize(f, 1<<20))
	out := bufio.NewWriterSize(os.Stdout, 1<<20)
	defer out.Flush()
	fset := token.NewFileSet()
	done := map[string]*types.Package{}
	n, errs := 0, 0
	for {
		var p P
		if d.Decode(&p) != nil { break }
		if p.ImportPath == "unsafe" { continue }
		own := strings.HasPrefix(p.Dir, root) && !strings.Contains(p.Dir, "/vendor/")
		if r, e := filepath.EvalSymlinks(p.Dir); e == nil && strings.Contains(r, "/staging/src/") { p.Dir = r; own = true }
		var files []*ast.File
		for _, g := range p.GoFiles {
			a, e := parser.ParseFile(fset, filepath.Join(p.Dir, g), nil, parser.SkipObjectResolution)
			if a != nil { files = append(files, a) }
			_ = e
		}
		info := &types.Info{Uses: map[*ast.Ident]types.Object{}}
		cfg := types.Config{Importer: imp{done, p.ImportMap}, IgnoreFuncBodies: !own, FakeImportC: true, Error: func(error) { errs++ }}
		if !own { info = nil }
		pk, _ := cfg.Check(p.ImportPath, fset, files, info)
		done[p.ImportPath] = pk
		if !own { continue }
		n++
		rel := func(s string) string { return strings.TrimPrefix(s, root+"/") }
		for _, a := range files {
			for _, dc := range a.Decls {
				var caller token.Position
				if fd, ok := dc.(*ast.FuncDecl); ok { caller = fset.Position(fd.Pos()) }
				ast.Inspect(dc, func(x ast.Node) bool {
					c, ok := x.(*ast.CallExpr)
					if !ok { return true }
					fn := c.Fun
					for { if ix, ok := fn.(*ast.IndexExpr); ok { fn = ix.X } else if ix, ok := fn.(*ast.ParenExpr); ok { fn = ix.X } else { break } }
					var id *ast.Ident
					switch t := fn.(type) { case *ast.Ident: id = t; case *ast.SelectorExpr: id = t.Sel }
					if id == nil { return true }
					if o, ok := info.Uses[id].(*types.Func); ok && o.Pos().IsValid() {
						q := fset.Position(o.Origin().Pos())
						if strings.HasPrefix(q.Filename, root) && !strings.Contains(q.Filename, "/vendor/") {
							fmt.Fprintf(out, "%s\t%d\t%s\t%d\t%d\t%s\n", rel(fset.Position(c.Pos()).Filename), caller.Line, rel(q.Filename), q.Line, fset.Position(c.Pos()).Line, o.Name())
						}
					}
					return true
				})
			}
		}
	}
	fmt.Fprintln(os.Stderr, "own packages", n, "type errors", errs)
}
